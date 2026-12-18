
import sqlite3
from project_paths import TEST_DB_PATH

conn = sqlite3.connect(TEST_DB_PATH)
cursor = conn.cursor()

tables = cursor.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
    AND name NOT LIKE 'sqlite_%'
    ORDER BY name
""").fetchall()

print("DATABASE:", TEST_DB_PATH)

for (table_name,) in tables:
    print(f"\nTABLE: {table_name}")

    columns = cursor.execute(
        f'PRAGMA table_info("{table_name}")'
    ).fetchall()

    for column in columns:
        print(f"  {column[1]} ({column[2]})")

conn.close()
