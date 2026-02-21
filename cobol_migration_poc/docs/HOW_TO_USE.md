## How to Use - Migrate to SQLITE

1. Generate dummy COBOL_data
```python
python3 generate_cobol_data.py
```

2. Migrate to SQLite
```python
python3 migrate_to_sqlite.py
```

3. Query the database
```python
sqlite3 employee.db "SELECT * FROM employee LIMIT 5;"
```

## Migrate to PostgreSQL STEPS

1. Install Python dependencies
```bash
pip install psycopg2-binary
```

Or install all dependencies:

```bash
pip install -r requirements.txt
```

2. Start the docker app (if Postgresql server not available). Start postgreSQL

```
docker-compose up -d
```

3. Wait fr few seconds, then migrate
```python
python3 migrate_to_postgresql.py
```

4. Verify data
```
docker exec -it cobol-postgres psql -U postgres -d cobol_migration -c "SELECT * FROM employee LIMIT 5;"
```

5. Stop postgreSQL when done
```
docker-compose down