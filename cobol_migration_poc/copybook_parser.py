"""
COBOL Copybook Parser Module
Parses COBOL copybook files and extracts field definitions
"""

import re
from typing import List, Dict, Any


class FieldDefinition:
    """Represents a single field definition from a copybook"""

    def __init__(self, level, name, pic_clause, usage=None, is_redefines=False, redefines_field=None):
        self.level = level
        self.name = name
        self.pic_clause = pic_clause
        self.usage = usage
        self.is_redefines = is_redefines
        self.redefines_field = redefines_field
        self.position = 0
        self.length = 0
        self.data_type = None
        self.children = []

    def __repr__(self):
        return f"Field({self.name}, level={self.level}, pic={self.pic_clause}, pos={self.position}, len={self.length}, type={self.data_type})"


class CopybookParser:
    """Parses COBOL copybook files"""

    def __init__(self, copybook_path):
        self.copybook_path = copybook_path
        self.fields = []
        self.flat_fields = []

    def parse(self):
        """Parse the copybook file"""
        with open(self.copybook_path, 'r') as f:
            lines = f.readlines()

        # Parse all field definitions
        self._parse_fields(lines)

        # Calculate positions and lengths
        self._calculate_positions()

        # Flatten the hierarchy for easier access
        self._flatten_fields()

        return self.flat_fields

    def _parse_fields(self, lines):
        """Parse field definitions from copybook lines"""
        field_pattern = re.compile(r'^\s*(\d{2})\s+([A-Z0-9\-]+)\s+(.*)', re.IGNORECASE)

        current_parent = None
        field_stack = []

        for line in lines:
            # Skip comment lines
            if line.strip().startswith('*'):
                continue

            match = field_pattern.match(line)
            if not match:
                continue

            level = int(match.group(1))
            name = match.group(2).strip()
            rest = match.group(3).strip()

            # Check for REDEFINES
            is_redefines = 'REDEFINES' in rest.upper()
            redefines_field = None
            if is_redefines:
                redefines_match = re.search(r'REDEFINES\s+([A-Z0-9\-]+)', rest, re.IGNORECASE)
                if redefines_match:
                    redefines_field = redefines_match.group(1)

            # Extract PIC clause
            pic_match = re.search(r'PIC\s+([SX9V\(\)0-9]+)', rest, re.IGNORECASE)
            pic_clause = pic_match.group(1) if pic_match else None

            # Extract USAGE clause (COMP-3, etc.)
            usage_match = re.search(r'COMP-3|COMP|COMPUTATIONAL-3|COMPUTATIONAL', rest, re.IGNORECASE)
            usage = usage_match.group(0).upper() if usage_match else None

            # Create field definition
            field = FieldDefinition(level, name, pic_clause, usage, is_redefines, redefines_field)

            # Determine data type
            if pic_clause:
                field.data_type = self._determine_data_type(pic_clause, usage)
                field.length = self._calculate_field_length(pic_clause, usage)

            # Build hierarchy
            while field_stack and field_stack[-1].level >= level:
                field_stack.pop()

            if field_stack:
                field_stack[-1].children.append(field)
            else:
                self.fields.append(field)

            if level < 49:  # Group items can have children
                field_stack.append(field)

    def _determine_data_type(self, pic_clause, usage):
        """Determine the data type from PIC clause and USAGE"""
        if usage and 'COMP-3' in usage:
            return 'COMP-3'
        elif 'X' in pic_clause:
            return 'ALPHANUMERIC'
        elif '9' in pic_clause:
            if 'V' in pic_clause:
                return 'NUMERIC_DECIMAL'
            else:
                return 'NUMERIC'
        return 'UNKNOWN'

    def _calculate_field_length(self, pic_clause, usage):
        """Calculate the storage length of a field"""
        if usage and 'COMP-3' in usage:
            # For COMP-3, calculate packed decimal length
            # PIC S9(7)V99 -> 7+2 = 9 digits -> (9+1)/2 = 5 bytes
            digits = self._count_digits(pic_clause)
            return (digits + 1) // 2
        else:
            # For display fields, count characters
            return self._count_characters(pic_clause)

    def _count_digits(self, pic_clause):
        """Count total digits in a PIC clause"""
        # Remove V (implied decimal point)
        pic_clause = pic_clause.replace('V', '').replace('S', '')

        total = 0
        # Match patterns like 9(7) or 9(2) or just 9
        for match in re.finditer(r'9(\((\d+)\))?', pic_clause):
            if match.group(2):
                total += int(match.group(2))
            else:
                total += 1

        return total

    def _count_characters(self, pic_clause):
        """Count total characters in a PIC clause"""
        total = 0

        # Match patterns like X(30), 9(6), etc.
        for match in re.finditer(r'[X9](\((\d+)\))?', pic_clause):
            if match.group(2):
                total += int(match.group(2))
            else:
                total += 1

        return total

    def _calculate_positions(self):
        """Calculate field positions in the record"""
        position = 0

        def traverse(fields, current_pos):
            pos = current_pos
            for field in fields:
                if field.is_redefines:
                    # REDEFINES uses the same position as the field it redefines
                    # Find the redefined field
                    redefined = self._find_field_by_name(field.redefines_field)
                    if redefined:
                        field.position = redefined.position
                    continue

                if field.children:
                    # Group item
                    field.position = pos
                    child_start = pos
                    child_end = traverse(field.children, child_start)
                    field.length = child_end - child_start
                    pos = child_end
                else:
                    # Elementary item
                    field.position = pos
                    pos += field.length

            return pos

        traverse(self.fields, position)

    def _find_field_by_name(self, name):
        """Find a field by name in the hierarchy"""
        def search(fields):
            for field in fields:
                if field.name == name:
                    return field
                if field.children:
                    result = search(field.children)
                    if result:
                        return result
            return None

        return search(self.fields)

    def _flatten_fields(self):
        """Flatten the field hierarchy for easier access"""
        def traverse(fields):
            for field in fields:
                # Only include elementary items (fields with PIC clauses)
                if field.pic_clause:
                    self.flat_fields.append(field)
                if field.children:
                    traverse(field.children)

        traverse(self.fields)

    def get_record_length(self):
        """Get the total record length"""
        if not self.flat_fields:
            return 0

        # Find the maximum position + length, excluding REDEFINES
        max_end = 0
        for field in self.flat_fields:
            if not field.is_redefines:
                end = field.position + field.length
                if end > max_end:
                    max_end = end

        return max_end

    def print_layout(self):
        """Print the copybook layout for debugging"""
        print(f"\nCopybook Layout: {self.copybook_path}")
        print(f"Record Length: {self.get_record_length()} bytes")
        print("-" * 80)
        print(f"{'Field Name':<30} {'Type':<15} {'Pos':<5} {'Len':<5} {'PIC':<15}")
        print("-" * 80)

        for field in self.flat_fields:
            redef = " (REDEFINES)" if field.is_redefines else ""
            print(f"{field.name:<30} {field.data_type:<15} {field.position:<5} {field.length:<5} {field.pic_clause:<15}{redef}")


if __name__ == '__main__':
    # Test the parser
    parser = CopybookParser('employee.cpy')
    fields = parser.parse()
    parser.print_layout()