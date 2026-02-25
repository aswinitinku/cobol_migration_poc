"""
COBOL to PostgreSQL Migration Script
Reads EBCDIC COBOL data files and migrates them to PostgreSQL database
Supports both INSERT and COPY methods for data loading
"""

import psycopg2
import io
from copybook_parser import CopybookParser
from azure.storage.blob import BlobServiceClient
import os 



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


def create_postgresql_schema(parser, cursor):
    """Create PostgreSQL table schema based on copybook"""
    # Map COBOL types to PostgreSQL types
    field_definitions = []

    for field in parser.flat_fields:
        if field.is_redefines:
            # Skip REDEFINES fields or create with special naming
            field_name = field.name.replace('-', '_') + '_REDEF'
        else:
            field_name = field.name.replace('-', '_')

        # Determine PostgreSQL type
        if field.data_type == 'COMP-3':
            # Use NUMERIC for packed decimals with precision
            sql_type = 'NUMERIC(15, 2)'
        elif field.data_type == 'NUMERIC':
            # Use BIGINT for display numerics
            sql_type = 'BIGINT'
        elif field.data_type == 'NUMERIC_DECIMAL':
            sql_type = 'NUMERIC(15, 2)'
        elif field.data_type == 'ALPHANUMERIC':
            # Use VARCHAR with appropriate length
            sql_type = f'VARCHAR({field.length * 2})'  # Allow extra space for UTF-8
        else:
            sql_type = 'TEXT'

        field_definitions.append(f"{field_name} {sql_type}")

    # Drop table if exists and create new
    drop_table_sql = "DROP TABLE IF EXISTS employee CASCADE"
    cursor.execute(drop_table_sql)

    # Create table
    create_table_sql = f"""
    CREATE TABLE employee (
        id SERIAL PRIMARY KEY,
        {', '.join(field_definitions)}
    )
    """

    cursor.execute(create_table_sql)
    return [f.name.replace('-', '') if not f.is_redefines else f.name.replace('-', '') + '_REDEF' for f in parser.flat_fields]


def insert_record_standard(record, field_names, cursor):
    """Insert a record using standard INSERT statement"""
    # Filter out REDEFINES fields for the main insert
    filtered_record = {}
    filtered_names = []

    for field_name in field_names:
        if '_REDEF' in field_name:
            continue
        if field_name in record:
            filtered_record[field_name] = record[field_name]
            filtered_names.append(field_name)

    placeholders = ', '.join(['%s' for _ in filtered_names])
    columns = ', '.join(filtered_names)

    insert_sql = f"INSERT INTO employee ({columns}) VALUES ({placeholders})"

    values = [filtered_record[name] for name in filtered_names]
    cursor.execute(insert_sql, values)


def migrate_using_inserts(cobol_data, parser, cursor, record_length):
    """Migrate data using individual INSERT statements"""
    num_records = len(cobol_data) // record_length
    field_names = [f.name.replace('-', '_') for f in parser.flat_fields if not f.is_redefines]

    print(f"Migrating {num_records} records using INSERT statements...")
    records_migrated = 0

    for i in range(num_records):
        start = i * record_length
        end = start + record_length
        record_data = cobol_data[start:end]

        # Decode record
        record = read_cobol_record(record_data, parser)

        # Insert into PostgreSQL
        insert_record_standard(record, field_names, cursor)

        records_migrated += 1

        if records_migrated % 5 == 0 or records_migrated == num_records:
            print(f"  Migrated {records_migrated}/{num_records} records...")

    return records_migrated


def migrate_using_copy(cobol_data, parser, cursor, record_length):
    """Migrate data using PostgreSQL COPY command (high performance)"""
    num_records = len(cobol_data) // record_length
    field_names = [f.name.replace('-', '_') for f in parser.flat_fields if not f.is_redefines]

    print(f"Migrating {num_records} records using COPY command...")

    # Create CSV data in memory
    csv_buffer = io.StringIO()

    for i in range(num_records):
        start = i * record_length
        end = start + record_length
        record_data = cobol_data[start:end]

        # Decode record
        record = read_cobol_record(record_data, parser)

        # Write CSV row
        row_values = []
        for field_name in field_names:
            value = record.get(field_name, '')
            # Escape special characters for CSV
            if isinstance(value, str):
                value = value.replace('\\', '\\\\').replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t')
            row_values.append(str(value))

        csv_buffer.write('\t'.join(row_values) + '\n')

        if (i + 1) % 5 == 0 or (i + 1) == num_records:
            print(f"  Prepared {i + 1}/{num_records} records...")

    # Reset buffer position
    csv_buffer.seek(0)

    # Use COPY command
    columns = ', '.join(field_names)
    copy_sql = f"COPY employee ({columns}) FROM STDIN"

    print("Executing COPY command...")
    cursor.copy_expert(copy_sql, csv_buffer)

    return num_records


def migrate_to_postgresql(copybook_path, data_path, db_config, use_copy=True):
    """
    Main migration function

    Args:
        copybook_path: Path to COBOL copybook file
        data_path: Path to EBCDIC data file
        db_config: Dictionary with PostgreSQL connection parameters
        use_copy: If True, use COPY command (faster); if False, use INSERT statements
    """
    print(f"Starting migration from {data_path} to PostgreSQL...")
    print(f"Migration method: {'COPY (high performance)' if use_copy else 'INSERT (standard)'}")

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

    # Connect to PostgreSQL
    print(f"\nConnecting to PostgreSQL database: {db_config.get('database', 'N/A')}")
    conn = psycopg2.connect(**db_config)
    cursor = conn.cursor()

    # Create table
    print("Creating table schema...")
    field_names = create_postgresql_schema(parser, cursor)
    conn.commit()

    # Migrate records
    print("\nMigrating records...")
    try:
        if use_copy:
            records_migrated = migrate_using_copy(cobol_data, parser, cursor, record_length)
        else:
            records_migrated = migrate_using_inserts(cobol_data, parser, cursor, record_length)

        # Commit transaction
        conn.commit()

        # Print sample data
        print("\nSample data from PostgreSQL:")
        cursor.execute("SELECT * FROM employee LIMIT 5")
        rows = cursor.fetchall()

        # Get column names
        cursor.execute("""
            SELECT column_name
            FROM information_schema.columns
            WHERE table_name = 'employee'
            ORDER BY ordinal_position
        """)
        columns = [col[0] for col in cursor.fetchall()]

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

        cursor.execute("SELECT emp_name, emp_salary, emp_dept_code FROM employee LIMIT 3")
        print("\nSample employee data:")
        for row in cursor.fetchall():
            print(f"  Name: {row[0]:<30} Salary: ${row[1]:>10.2f}  Dept: {row[2]}")

        print(f"\nMigration completed successfully!")

    except Exception as e:
        conn.rollback()
        print(f"\nError during migration: {e}")
        raise
    finally:
        cursor.close()
        conn.close()

connection_string = os.getenv("BLOB_CONNECTION_STRING")
container_name = os.getenv("BLOB_CONTAINER_NAME")

blob_service_client = BlobServiceClient.from_connection_string(connection_string)
container_client = blob_service_client.get_container_client(container_name)

def download_blob(blob_name, local_file):
    blob_client = container_client.get_blob_client(blob_name)
    with open(local_file, "wb") as f:
        f.write(blob_client.download_blob().readall())

# Download files
download_blob("employee.cpy", "employee.cpy")
download_blob("employee.dat", "employee.dat")

def main():
    """Main entry point"""
    copybook_path = "employee.cpy"
    data_path = "employee.dat"

    # PostgreSQL connection configuration
    db_config = {
        'host': os.getenv("DB_HOST"),
        'database': os.getenv("DB_NAME"),
        'user': os.getenv("DB_USER"),
        'password': os.getenv("DB_PASSWORD"),
        'port': 5432
    }

    # You can change use_copy to False to use INSERT statements instead
    migrate_to_postgresql(copybook_path, data_path, db_config, use_copy=True)


if __name__ == '__main__':
    main()