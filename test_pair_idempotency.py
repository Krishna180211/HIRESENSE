
import sqlite3

DB_PATH = "archive/jobs_database_step6_test.db"

connection = sqlite3.connect(DB_PATH)

cursor = connection.cursor()

# 1. Check total records
cursor.execute("""
    SELECT COUNT(*)
    FROM duplicate_pairs
""")

total = cursor.fetchone()[0]

# 2. Check duplicate job pairs
cursor.execute("""
    SELECT JobID1, JobID2, COUNT(*)
    FROM duplicate_pairs
    GROUP BY JobID1, JobID2
    HAVING COUNT(*) > 1
""")

duplicates = cursor.fetchall()

# 3. Check duplicate PairIDs
cursor.execute("""
    SELECT PairID, COUNT(*)
    FROM duplicate_pairs
    GROUP BY PairID
    HAVING COUNT(*) > 1
""")

duplicate_ids = cursor.fetchall()

# 4. Check review status distribution
cursor.execute("""
    SELECT ReviewStatus, COUNT(*)
    FROM duplicate_pairs
    GROUP BY ReviewStatus
""")

review_statuses = cursor.fetchall()

print("========== DATABASE INTEGRITY ==========")
print("Total pair records:", total)
print("Duplicate job pairs:", len(duplicates))
print("Duplicate PairIDs:", len(duplicate_ids))

print("\nReview status distribution:")

for status, count in review_statuses:
    print(status, ":", count)

if duplicates or duplicate_ids:
    print("\nFAIL: Duplicate records detected.")
else:
    print("\nPASS: No duplicate pair records.")

connection.close()
