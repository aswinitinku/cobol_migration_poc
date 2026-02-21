# PostgreSQL Migration Testing Guide

This guide explains how to test the COBOL to PostgreSQL migration using Docker.

## Prerequisites

- Docker and Docker Compose installed
- Python 3.x installed
- psycopg2-binary Python package

## Quick Start with Docker

### Step 1: Install Python Dependencies

```bash
pip install psycopg2-binary
```

Or install all dependencies:

```bash
pip install -r requirements.txt
```

### Step 2: Start PostgreSQL with Docker

```bash
# Start PostgreSQL container
docker-compose up -d

# Wait for PostgreSQL to be ready (about 5 seconds) (Optional to run)
docker-compose logs -f postgres
# Press Ctrl+C once you see "database system is ready to accept connections"
```


The PostgreSQL server will be available at:
- *Host*: localhost
- *Port*: 5432
- *Database*: cobol_migration
- *User*: postgres
- *Password*: postgres

### Step 3: Generate COBOL Data (if not already done)

```bash
python3 generate_cobol_data.py
```

### Step 4: Run PostgreSQL Migration

```bash
python3 migrate_to_postgresql.py
```

This will:
1. Parse the COBOL copybook
2. Read the EBCDIC data file
3. Create the employee table in PostgreSQL
4. Migrate all records using the COPY command (high performance)
5. Display sample data and statistics

### Step 5: Verify Data in PostgreSQL

Connect to PostgreSQL using psql:

```bash
docker exec -it cobol-postgres psql -U postgres -d cobol_migration
```

Then run queries:

```sql
-- View table schema
\d employee

-- Count records
SELECT COUNT(*) FROM employee;

-- View sample data
SELECT emp_id, emp_name, emp_salary, emp_dept_code
FROM employee
LIMIT 5;

-- Query by department
SELECT emp_dept_code, COUNT(*), AVG(emp_salary) as avg_salary
FROM employee
GROUP BY emp_dept_code
ORDER BY avg_salary DESC;

-- Exit psql
\q
```

### Step 6: Stop PostgreSQL

```bash
# Stop the container
docker-compose down

# Stop and remove data (WARNING: deletes all data)
docker-compose down -v
```


## Configuration

### Default Configuration

The script uses these default settings (defined in migrate_to_postgresql.py):

```python
db_config = {
    'host': 'localhost',
    'database': 'cobol_migration',
    'user': 'postgres',
    'password': 'postgres',
    'port': 5432
}
```

### Custom Configuration

Create config_postgresql.py from the example:
Edit the file with your settings

```python
from config_postgresql import DB_CONFIG
```

## Migration Methods

The script supports two migration methods:

### 1. COPY Method (Default - High Performance)

Uses PostgreSQL's COPY command for bulk loading:

```python
migrate_to_postgresql(copybook_path, data_path, db_config, use_copy=True)
```

*Advantages*:
- *Much faster* for large datasets (10-100x faster than INSERT)
- Single transaction
- Efficient binary protocol

*Best for*: Production migrations with thousands or millions of records

### 2. INSERT Method (Standard)

Uses individual INSERT statements:

python
migrate_to_postgresql(copybook_path, data_path, db_config, use_copy=False)


*Advantages*:
- Better error messages per record
- Easier debugging
- Works with any PostgreSQL version

*Best for*: Development, testing, or troubleshooting

## Data Type Mapping

| COBOL Type | PostgreSQL Type | Example |
|------------|-----------------|---------|
| PIC X(n) | VARCHAR(n*2) | VARCHAR(60) for PIC X(30) |
| PIC 9(n) | BIGINT | BIGINT for PIC 9(10) |
| PIC S9(m)V99 COMP-3 | NUMERIC(15, 2) | NUMERIC(15, 2) for currency |

## Performance Testing

For large datasets, compare both methods:

bash
# Test with COPY (edit migrate_to_postgresql.py, set use_copy=True)
time python3 migrate_to_postgresql.py

# Test with INSERT (edit migrate_to_postgresql.py, set use_copy=False)
time python3 migrate_to_postgresql.py


Expected performance (for reference):
- *COPY method*: ~10,000-50,000 records/second
- *INSERT method*: ~100-1,000 records/second

## Troubleshooting

### Connection Refused


psycopg2.OperationalError: could not connect to server: Connection refused


*Solution*: Ensure PostgreSQL is running:
```bash
docker-compose ps
docker-compose up -d
```

### Database Does Not Exist

```
psycopg2.OperationalError: database "cobol_migration" does not exist
```

*Solution*: The database is created automatically by Docker. Restart the container:
```bash
docker-compose down
docker-compose up -d
```

### Authentication Failed

```
psycopg2.OperationalError: FATAL: password authentication failed
```

*Solution*: Check your credentials in the script match docker-compose.yml

### Module Not Found: psycopg2

```
ModuleNotFoundError: No module named 'psycopg2'
```

*Solution*: Install the package:
```bash
pip install psycopg2-binary
```

## Advanced: Using Remote PostgreSQL

To connect to a remote PostgreSQL server:

1. Update the connection config:
```python
db_config = {
    'host': 'your-postgres-server.com',
    'database': 'your_database',
    'user': 'your_username',
    'password': 'your_password',
    'port': 5432
}
```

2. Ensure the server allows remote connections
3. Configure firewall to allow port 5432
4. Update pg_hba.conf if needed

## Comparing SQLite vs PostgreSQL

Both scripts produce equivalent results:

```bash
# SQLite
python3 migrate_to_sqlite.py
sqlite3 employee.db "SELECT COUNT(*) FROM employee;"

# PostgreSQL
python3 migrate_to_postgresql.py
docker exec -it cobol-postgres psql -U postgres -d cobol_migration -c "SELECT COUNT(*) FROM employee;"
```

*Key Differences*:
- PostgreSQL uses NUMERIC for precise decimals; SQLite uses REAL
- PostgreSQL uses VARCHAR; SQLite uses TEXT
- PostgreSQL supports concurrent access; SQLite is file-based
- PostgreSQL has better performance for large datasets

## Next Steps

After successful migration, you can:

1. *Create indexes* for better query performance:
   ```sql
   CREATE INDEX idx_emp_dept ON employee(emp_dept_code);
   CREATE INDEX idx_emp_name ON employee(emp_name);
   ```

2. *Add constraints*:
   ```sql
   ALTER TABLE employee ADD CONSTRAINT chk_salary CHECK (emp_salary > 0);
   ```

3. *Export to CSV*:
   ```bash
   docker exec -it cobol-postgres psql -U postgres -d cobol_migration -c "\COPY employee TO '/tmp/employees.csv' CSV HEADER"
   ```

4. *Backup the database*:
   ```bash
   docker exec -it cobol-postgres pg_dump -U postgres cobol_migration > backup.sql
   ```