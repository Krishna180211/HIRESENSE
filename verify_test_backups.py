
import sqlite3
from pathlib import Path
import chromadb
import filecmp

base = Path.cwd()

source_db = base / "archive/jobs_database_step6_test.db"
backup_db = base / "archive/jobs_database_step6_test_backup_20261213_142051.db"

source_vector = base / "vector_db_step6_test"
backup_vector = base / "vector_db_step6_test_backup_20261213_142051"

# 1. SQLite verification
for label, path in [
    ("SOURCE", source_db),
    ("BACKUP", backup_db)
]:
    conn = sqlite3.connect(path)

    integrity = conn.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0]

    count = conn.execute(
        "SELECT COUNT(*) FROM job_descriptions"
    ).fetchone()[0]

    print(f"\n{label} SQLITE")
    print("Integrity:", integrity)
    print("Job records:", count)

    conn.close()

# 2. ChromaDB directory comparison
comparison = filecmp.dircmp(
    source_vector,
    backup_vector
)

print("\nCHROMADB BACKUP")
print("Left-only:", comparison.left_only)
print("Right-only:", comparison.right_only)
print("Different:", comparison.diff_files)

# 3. Open backup ChromaDB
client = chromadb.PersistentClient(
    path=str(backup_vector)
)

collection = client.get_collection("job_embeddings")

print("Collection:", collection.name)
print("Vector count:", collection.count())

print("\nBACKUP VERIFICATION FINISHED")
