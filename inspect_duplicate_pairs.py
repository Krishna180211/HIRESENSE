
import sqlite3

DB_PATH = "archive/jobs_database_step6_test.db"

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

print("\n========== REVIEW STATUS COUNTS ==========")

cursor.execute("""
    SELECT ReviewStatus, COUNT(*)
    FROM duplicate_pairs
    GROUP BY ReviewStatus
""")

for row in cursor.fetchall():
    print(row)

print("\n========== CLASSIFICATION COUNTS ==========")

cursor.execute("""
    SELECT Classification, COUNT(*)
    FROM duplicate_pairs
    GROUP BY Classification
""")

for row in cursor.fetchall():
    print(row)

print("\n========== RECENT DUPLICATE RECORDS ==========")

cursor.execute("""
    SELECT
        JobID1,
        JobID2,
        CompanyScore,
        TitleScore,
        DescriptionScore,
        TotalScore,
        Classification,
        ReviewStatus,
        DetectedAt
    FROM duplicate_pairs
    ORDER BY DetectedAt DESC
    LIMIT 30
""")

for row in cursor.fetchall():
    print("\n------------------------------")
    print("JobID 1:", row[0])
    print("JobID 2:", row[1])
    print("Company Score:", row[2])
    print("Title Score:", row[3])
    print("Description Score:", row[4])
    print("Total Score:", row[5])
    print("Classification:", row[6])
    print("Review Status:", row[7])
    print("Detected At:", row[8])

conn.close()
