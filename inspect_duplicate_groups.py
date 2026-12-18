
import sqlite3
import re

from project_paths import TEST_DB_PATH


def normalize(value):
    value = str(value or "").lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def inspect_duplicates():

    conn = sqlite3.connect(TEST_DB_PATH)
    conn.row_factory = sqlite3.Row

    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            JobID,
            Title,
            Company,
            Location,
            Source,
            ExternalID,
            ApplicationURL,
            PostedDate,
            IsActive,
            Responsibilities
        FROM job_descriptions
        WHERE Source != 'Kaggle'
    """)

    jobs = cursor.fetchall()

    conn.close()

    groups = {}

    for job in jobs:

        company = normalize(job["Company"])
        title = normalize(job["Title"])
        location = normalize(job["Location"])

        if not company or not title or not location:
            continue

        key = (company, title, location)

        groups.setdefault(key, []).append(job)

    duplicates = [
        group for group in groups.values()
        if len(group) > 1
    ]

    print("Possible duplicate groups:", len(duplicates))

    for index, group in enumerate(duplicates, 1):

        print("\n" + "=" * 75)
        print(f"GROUP {index}")
        print("=" * 75)

        for job in group:

            print("\nJobID:", job["JobID"])
            print("Title:", job["Title"])
            print("Company:", job["Company"])
            print("Location:", job["Location"])
            print("Source:", job["Source"])
            print("ExternalID:", job["ExternalID"])
            print("Posted:", job["PostedDate"])
            print("Active:", job["IsActive"])
            print("URL:", job["ApplicationURL"])

            description = (
                job["Responsibilities"] or ""
            )

            print("Description:")
            print(description[:500])

            print("-" * 50)


if __name__ == "__main__":
    inspect_duplicates()
