"""
COBOL to SQLite Migration Script
Reads EBCDIC COBOL data files and migrates them to SQLite database
"""

import sqlite3
import struct
from copybook_parser import CopybookParser


def decode_comp3(data):
    """
    Decode COMP-3 (packed decimal) data
    Each byte contains 2 digits, last nibble is sign (C=positive, D=negative, F=unsigned)
    """
    if not data:
        return 0.0

    # Convert bytes to string of hex digits
    hex_string = data.hex().upper()

    # Extract sign from last nibble
    last_nibble = hex_string[-1]
    if last_nibble == 'D':
        sign = -1
    else:
        sign = 1

    # Extract digits (all except last nibble)
    digits = hex_string[:-1]

    # Convert to number
    if not digits:
        return 0.0

    # Convert to integer
    number = int(digits) * sign

    # Divide by 100 to get decimal value (assuming 2 decimal places)
    return number / 100.0


def decode_ebcdic_string(data):
    """Decode EBCDIC string to UTF-8"""
    try:
        return data.decode('cp037').strip()
    except:
        return data.decode('cp037', errors='ignore').strip()


def decode_numeric_display(data):
    """Decode numeric display field (PIC 9) from EBCDIC"""
    try:
        text = data.decode('cp037')
        return int(text)
    except:
        return 0


def read_cobol_record(data, parser):
    """Read and decode a single COBOL record"""
    record = {}

    for field in parser.flat_fields:
        # Skip REDEFINES fields (we'll handle them separately if needed)
        if field.is_redefines:
            continue

        position = field.position
        length = field.length
        field_data = data[position:position + length]

        # Decode based on data type
        if field.data_type == 'COMP-3':
            value = decode_comp3(field_data)
        elif field.data_type == 'NUMERIC' or field.data_type == 'NUMERIC_DECIMAL':
            value = decode_numeric_display(field_data)
        elif field.data_type == 'ALPHANUMERIC':
            value = decode_ebcdic_string(field_data)
        else:
            value = field_data.hex()

        record[field.name.replace('-', '_')] = value

    return record


def create_sqlite_schema(parser, cursor):
    """Create SQLite table schema based on copybook"""
    # Map COBOL types to SQLite types
    field_definitions = []

    for field in parser.flat_fields:
        if field.is_redefines:
            # Skip REDEFINES fields or create with special naming
            field_name = field.name.replace('-', '_') + '_REDEF'
        else:
            field_name = field.name.replace('-', '_')

        # Determine SQLite type
        if field.data_type == 'COMP-3':
            sql_type = 'REAL'
        elif field.data_type == 'NUMERIC' or field.data_type == 'NUMERIC_DECIMAL':
            sql_type = 'INTEGER'
        elif field.data_type == 'ALPHANUMERIC':
            sql_type = 'TEXT'
        else:
            sql_type = 'TEXT'

        field_definitions.append(f"{field_name} {sql_type}")

    # Create table
    create_table_sql = f"""
    CREATE TABLE IF NOT EXISTS employee (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        {', '.join(field_definitions)}
    )
    """

    cursor.execute(create_table_sql)
    return [f.name.replace('-', '_') if not f.is_redefines else f.name.replace('-', '_') + '_REDEF' for f in parser.flat_fields]


def insert_record(record, field_names, cursor):
    """Insert a record into SQLite"""
    # Filter out REDEFINES fields for the main insert
    filtered_record = {}
    filtered_names = []

    for field_name in field_names:
        if '_REDEF' in field_name:
            continue
        if field_name in record:
            filtered_record[field_name] = record[field_name]
            filtered_names.append(field_name)

    placeholders = ', '.join(['?' for _ in filtered_names])
    columns = ', '.join(filtered_names)

    insert_sql = f"INSERT INTO employee ({columns}) VALUES ({placeholders})"

    values = [filtered_record[name] for name in filtered_names]
    cursor.execute(insert_sql, values)


def migrate_to_sqlite(copybook_path, data_path, db_path):
    """Main migration function"""
    print(f"Starting migration from {data_path} to {db_path}...")

    # Parse copybook
    print("\nParsing copybook...")
    parser = CopybookParser(copybook_path)
    parser.parse()
    parser.print_layout()

    record_length = parser.get_record_length()

    # Read COBOL data file
    print(f"\nReading COBOL data file...")
    with open(data_path, 'rb') as f:
        cobol_data = f.read()

    # Calculate number of records
    num_records = len(cobol_data) // record_length
    print(f"Found {num_records} records ({len(cobol_data)} bytes, {record_length} bytes per record)")

    # Connect to SQLite
    print(f"\nConnecting to SQLite database: {db_path}")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Create table
    print("Creating table schema...")
    field_names = create_sqlite_schema(parser, cursor)

    # Migrate records
    print("\nMigrating records...")
    records_migrated = 0

    for i in range(num_records):
        start = i * record_length
        end = start + record_length
        record_data = cobol_data[start:end]

        # Decode record
        record = read_cobol_record(record_data, parser)

        # Insert into SQLite
        insert_record(record, field_names, cursor)

        records_migrated += 1

        if records_migrated % 5 == 0 or records_migrated == num_records:
            print(f"  Migrated {records_migrated}/{num_records} records...")

    # Commit and close
    conn.commit()

    # Print sample data
    print("\nSample data from SQLite:")
    cursor.execute("SELECT * FROM employee LIMIT 5")
    rows = cursor.fetchall()

    # Get column names
    cursor.execute("PRAGMA table_info(employee)")
    columns = [col[1] for col in cursor.fetchall()]

    print(f"\nColumns: {', '.join(columns)}")
    print("-" * 120)

    for row in rows:
        print(row)

    # Print statistics
    print("\n" + "=" * 80)
    print("Migration Summary:")
    print("=" * 80)
    cursor.execute("SELECT COUNT(*) FROM employee")
    count = cursor.fetchone()[0]
    print(f"Total records migrated: {count}")

    cursor.execute("SELECT EMP_NAME, EMP_SALARY, EMP_DEPT_CODE FROM employee LIMIT 3")
    print("\nSample employee data:")
    for row in cursor.fetchall():
        print(f"  Name: {row[0]:<30} Salary: ${row[1]:>10,.2f}  Dept: {row[2]}")

    conn.close()
    print(f"\nMigration completed successfully!")
    print(f"Database saved to: {db_path}")


def main():
    """Main entry point"""
    copybook_path = 'employee.cpy'
    data_path = 'employee.dat'
    db_path = 'employee.db'

    migrate_to_sqlite(copybook_path, data_path, db_path)


if __name__ == '__main__':
    main()