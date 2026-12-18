
import sqlite3
from project_paths import TEST_DB_PATH

conn = sqlite3.connect(TEST_DB_PATH)
cursor = conn.cursor()

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
""")
total = cursor.fetchone()[0]

cursor.execute("""
    SELECT COUNT(DISTINCT JobID)
    FROM job_descriptions
""")
unique = cursor.fetchone()[0]

cursor.execute("""
    SELECT JobID, COUNT(*)
    FROM job_descriptions
    GROUP BY JobID
    HAVING COUNT(*) > 1
""")
duplicates = cursor.fetchall()

print("Total jobs:", total)
print("Unique JobIDs:", unique)
print("Duplicate groups:", len(duplicates))

if total == unique and not duplicates:
    print("SUCCESS: All JobIDs are unique.")
else:
    print("ERROR: Duplicate JobIDs still exist.")

conn.close()
