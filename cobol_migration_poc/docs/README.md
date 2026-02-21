# COBOL to SQLite Migration POC

This proof-of-concept demonstrates migrating COBOL mainframe database files to SQLite (which can easily be adapted for PostgreSQL). The POC handles authentic mainframe data formats including EBCDIC encoding, COMP-3 packed decimals, and various COBOL data types.

## Features Demonstrated

- *COBOL Copybook Parsing*: Interprets PIC clauses (X, 9, S9, V) and USAGE clauses (COMP-3)
- *EBCDIC Encoding*: Authentic mainframe character encoding (IBM cp037)
- *COMP-3 Packed Decimal*: Encoding and decoding of mainframe numeric format
- *Data Type Mapping*: COBOL to SQLite type conversion
- *Pure Python*: No external dependencies required

## Project Structure

```
COBOL/
├── employee.cpy              # COBOL copybook definition
├── employee.dat              # Generated EBCDIC data file (binary)
├── employee.db               # SQLite database (created by migration)
├── copybook_parser.py        # Copybook parsing module
├── generate_cobol_data.py    # Data generation script
├── migrate_to_sqlite.py      # Main migration script
├── requirements.txt          # Python dependencies (none needed!)
└── README.md                 # This file
```


## Quick Start

### Step 1: Generate Dummy COBOL Data

```bash
python3 generate_cobol_data.py
```

This creates employee.dat with 15 employee records in EBCDIC format with COMP-3 encoded decimals.

*Output*:
- Creates employee.dat (1170 bytes = 15 records × 78 bytes)
- Shows copybook layout and field positions

### Step 2: Migrate to SQLite

```bash
python3 migrate_to_sqlite.py
```

This reads the EBCDIC data and migrates it to SQLite.

*Output*:
- Creates employee.db SQLite database
- Shows migration progress and sample data
- Verifies COMP-3 decoding and EBCDIC conversion

### Step 3: Query the Database

```bash
sqlite3 employee.db "SELECT * FROM employee LIMIT 5;"
```

Or use any SQLite client to explore the data.

## COBOL Copybook Structure

The employee.cpy copybook defines an employee record with these fields:

| Field | Type | Description | Storage |
|-------|------|-------------|---------|
| EMP-ID | PIC 9(6) | Employee ID | 6 bytes display |
| EMP-NAME | PIC X(30) | Employee name | 30 bytes EBCDIC |
| EMP-SALARY | PIC S9(7)V99 COMP-3 | Salary with 2 decimals | 5 bytes packed |
| HIRE-YEAR | PIC 9(4) | Hire year | 4 bytes display |
| HIRE-MONTH | PIC 9(2) | Hire month | 2 bytes display |
| HIRE-DAY | PIC 9(2) | Hire day | 2 bytes display |
| EMP-DEPT-CODE | PIC X(4) | Department code | 4 bytes EBCDIC |
| EMP-STATUS | PIC X(1) | Status (A/I/T) | 1 byte EBCDIC |
| EMP-PHONE | PIC 9(10) | Phone number | 10 bytes display |
| EMP-BONUS | PIC S9(5)V99 COMP-3 | Bonus with 2 decimals | 4 bytes packed |
| EMP-UNION-INFO | PIC X(10) | Union information | 10 bytes EBCDIC |

*Total Record Length*: 78 bytes

## Technical Details

### EBCDIC Encoding

EBCDIC (Extended Binary Coded Decimal Interchange Code) is the character encoding used on IBM mainframes. This POC uses the cp037 codec for conversion.

Example:
- 0xC1 in EBCDIC = 'A' in ASCII
- 0xF1 in EBCDIC = '1' in ASCII
- 0x40 in EBCDIC = space in ASCII

### COMP-3 Packed Decimal

COMP-3 (Computational-3) stores decimal numbers in a compressed format where each byte holds 2 digits, with the last nibble representing the sign.

*Example*: PIC S9(7)V99 storing 1234.56
- String: "123456" (multiply by 100 to remove decimal)
- Packed: 0x01 0x23 0x45 0x6C
- Last nibble: C = positive, D = negative, F = unsigned

*Storage Calculation*: For n digits, use (n+1)/2 bytes

### Data Type Mapping

| COBOL Type | SQLite Type | Description |
|------------|-------------|-------------|
| PIC X(n) | TEXT | Alphanumeric |
| PIC 9(n) | INTEGER | Numeric display |
| PIC S9(m)V9(n) COMP-3 | REAL | Signed packed decimal |

## Adapting to PostgreSQL

To migrate to PostgreSQL instead of SQLite:

- Follow postgresql_testing.md

## Testing the Parser

Test the copybook parser independently:

```bash
python3 copybook_parser.py
```

This displays the parsed field layout with positions, lengths, and types.

## Sample Output


Migration Summary:
================================================================================
Total records migrated: 15

Sample employee data:
  Name: EMILY DAVIS           Salary: $ 73,341.81  Dept: MK04
  Name: EMILY WILLIAMS        Salary: $ 44,964.75  Dept: OPS5
  Name: SARAH SMITH           Salary: $ 37,329.16  Dept: MK04



