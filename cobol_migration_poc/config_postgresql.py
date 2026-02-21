"""
PostgreSQL Configuration File
"""

# PostgreSQL connection configuration
DB_CONFIG = {
    'host': 'localhost',          # PostgreSQL server host
    'database': 'cobol_migration', # Database name
    'user': 'postgres',            # PostgreSQL username
    'password': 'postgres',        # PostgreSQL password
    'port': 5432                   # PostgreSQL port (default: 5432)
}

# Migration settings
USE_COPY_METHOD = True  # True: Use COPY (faster), False: Use INSERT statements

# Alternative: Read from environment variables
# import os
# DB_CONFIG = {
#     'host': os.getenv('PGHOST', 'localhost'),
#     'database': os.getenv('PGDATABASE', 'cobol_migration'),
#     'user': os.getenv('PGUSER', 'postgres'),
#     'password': os.getenv('PGPASSWORD', 'postgres'),
#     'port': int(os.getenv('PGPORT', 5432))
# }