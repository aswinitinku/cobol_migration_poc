"""
COBOL Data Generation Script
Generates dummy COBOL employee records in EBCDIC format with COMP-3 encoding
"""

import struct
import random
from datetime import datetime, timedelta
from copybook_parser import CopybookParser


def encode_comp3(value, num_bytes):
    """
    Encode a number as COMP-3 (packed decimal)
    Each byte contains 2 digits, last nibble is sign (C=positive, D=negative, F=unsigned)
    """
    # Convert to string and remove decimal point
    value_str = str(abs(int(value * 100)))  # Convert to cents/pennies
    value_str = value_str.zfill(num_bytes * 2 - 1)  # Pad with zeros

    # Determine sign nibble
    if value < 0:
        sign = 0xD  # Negative
    else:
        sign = 0xC  # Positive

    # Pack the digits
    result = bytearray()
    for i in range(0, len(value_str), 2):
        if i + 1 < len(value_str):
            high = int(value_str[i])
            low = int(value_str[i + 1])
        else:
            high = int(value_str[i])
            low = sign
            result.append((high << 4) | low)
            break
        result.append((high << 4) | low)
    else:
        # Add sign nibble at the end if not already added
        result[-1] = (result[-1] & 0xF0) | sign

    # Pad to the required number of bytes
    while len(result) < num_bytes:
        result.insert(0, 0x00)

    return bytes(result)


def encode_ebcdic_string(text, length):
    """Encode a string as EBCDIC, padding or truncating to the specified length"""
    # Truncate or pad with spaces
    text = text[:length].ljust(length)
    # Encode to EBCDIC (IBM037)
    return text.encode('cp037')


def encode_numeric_display(number, length):
    """Encode a number as EBCDIC display format (PIC 9)"""
    num_str = str(number).zfill(length)[:length]
    return num_str.encode('cp037')


def generate_employee_record(emp_id):
    """Generate a single employee record"""
    # Generate random employee data
    first_names = ['JOHN', 'JANE', 'MICHAEL', 'SARAH', 'DAVID', 'EMILY', 'ROBERT', 'LINDA']
    last_names = ['SMITH', 'JOHNSON', 'WILLIAMS', 'BROWN', 'JONES', 'GARCIA', 'MILLER', 'DAVIS']

    name = f"{random.choice(first_names)} {random.choice(last_names)}"
    salary = random.uniform(30000, 150000)

    # Random hire date in the last 20 years
    days_ago = random.randint(0, 365 * 20)
    hire_date = datetime.now() - timedelta(days=days_ago)

    dept_codes = ['HR01', 'IT02', 'FN03', 'MK04', 'OPS5']
    dept_code = random.choice(dept_codes)

    status = random.choice(['A', 'I', 'T'])  # Active, Inactive, Terminated

    phone = random.randint(2000000000, 9999999999)

    bonus = random.uniform(0, 10000)

    # For REDEFINES field, we'll store as union info text
    # but it can also be interpreted as union ID + dues
    union_id = random.randint(10000, 99999)
    union_dues = random.uniform(0, 100)

    record = {
        'emp_id': emp_id,
        'name': name,
        'salary': salary,
        'hire_year': hire_date.year,
        'hire_month': hire_date.month,
        'hire_day': hire_date.day,
        'dept_code': dept_code,
        'status': status,
        'phone': phone,
        'bonus': bonus,
        'union_id': union_id,
        'union_dues': union_dues
    }

    return record


def write_employee_record(record, parser):
    """Convert employee record to binary COBOL format"""
    # Get the record length
    record_length = parser.get_record_length()
    buffer = bytearray(record_length)

    # Write each field according to the copybook
    for field in parser.flat_fields:
        # Skip REDEFINES fields in initial write
        if field.is_redefines:
            continue

        position = field.position

        if field.name == 'EMP-ID':
            data = encode_numeric_display(record['emp_id'], field.length)
        elif field.name == 'EMP-NAME':
            data = encode_ebcdic_string(record['name'], field.length)
        elif field.name == 'EMP-SALARY':
            data = encode_comp3(record['salary'], field.length)
        elif field.name == 'HIRE-YEAR':
            data = encode_numeric_display(record['hire_year'], field.length)
        elif field.name == 'HIRE-MONTH':
            data = encode_numeric_display(record['hire_month'], field.length)
        elif field.name == 'HIRE-DAY':
            data = encode_numeric_display(record['hire_day'], field.length)
        elif field.name == 'EMP-DEPT-CODE':
            data = encode_ebcdic_string(record['dept_code'], field.length)
        elif field.name == 'EMP-STATUS':
            data = encode_ebcdic_string(record['status'], field.length)
        elif field.name == 'EMP-PHONE':
            data = encode_numeric_display(record['phone'], field.length)
        elif field.name == 'EMP-BONUS':
            data = encode_comp3(record['bonus'], field.length)
        elif field.name == 'EMP-UNION-INFO':
            # Store as text, but it can be reinterpreted as union_id + union_dues
            union_text = f"U{record['union_id']:05d}"
            data = encode_ebcdic_string(union_text, field.length)
        else:
            # Default: fill with spaces
            data = b' ' * field.length

        # Write to buffer
        buffer[position:position + len(data)] = data

    return bytes(buffer)


def main():
    """Main function to generate COBOL data file"""
    print("Generating COBOL employee data...")

    # Parse the copybook
    parser = CopybookParser('employee.cpy')
    parser.parse()
    parser.print_layout()

    # Generate 100 employee records
    num_records = 100
    output_file = 'employee.dat'

    with open(output_file, 'wb') as f:
        for emp_id in range(100001, 100001 + num_records):
            record = generate_employee_record(emp_id)
            binary_record = write_employee_record(record, parser)
            f.write(binary_record)

            print(f"Generated record for employee {emp_id}: {record['name']}")

    print(f"\nGenerated {num_records} records in {output_file}")
    print(f"File size: {num_records * parser.get_record_length()} bytes")


if __name__ == '__main__':
    main()