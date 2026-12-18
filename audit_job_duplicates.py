
import sqlite3
import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from project_paths import TEST_DB_PATH

DB_PATH = str(TEST_DB_PATH)


def normalize_text(value):
    value = str(value or "").lower().strip()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def normalize_url(url):
    if not url:
        return ""

    try:
        parts = urlsplit(url.strip())

        if not parts.scheme or not parts.netloc:
            return normalize_text(url)

        host = parts.netloc.lower().removeprefix("www.")

        query = [
            (key, value)
            for key, value in parse_qsl(parts.query)
            if not key.lower().startswith("utm_")
            and key.lower() not in {
                "ref", "source", "fbclid", "gclid"
            }
        ]

        path = parts.path.rstrip("/")

        return urlunsplit((
            "https",
            host,
            path,
            urlencode(sorted(query)),
            ""
        ))

    except Exception:
        return normalize_text(url)


def audit_duplicates():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("""
        SELECT JobID, Title, Company, Location,
               Source, ExternalID, ApplicationURL
        FROM job_descriptions
        WHERE Source != 'Kaggle'
    """)

    jobs = cursor.fetchall()
    conn.close()

    url_groups = {}
    detail_groups = {}
    source_id_groups = {}

    for job in jobs:
        source = job["Source"] or ""
        external_id = job["ExternalID"] or ""

        if source and external_id:
            key = (source.lower(), external_id.strip())
            source_id_groups.setdefault(key, []).append(job)

        url = normalize_url(job["ApplicationURL"])

        if url:
            url_groups.setdefault(url, []).append(job)

        company = normalize_text(job["Company"])
        title = normalize_text(job["Title"])
        location = normalize_text(job["Location"])

        if company and title and location:
            key = (company, title, location)
            detail_groups.setdefault(key, []).append(job)

    def print_groups(title, groups):
        duplicates = [
            group for group in groups.values()
            if len(group) > 1
        ]

        print("\n" + "=" * 65)
        print(title)
        print("=" * 65)
        print("Duplicate groups:", len(duplicates))

        for index, group in enumerate(duplicates, 1):
            print(f"\nGroup {index}:")

            for job in group:
                print(
                    f"  {job['Title']} | "
                    f"{job['Company']} | "
                    f"{job['Source']} | "
                    f"{job['JobID']}"
                )

    print("Total external jobs:", len(jobs))

    print_groups("DUPLICATES BY SOURCE + EXTERNAL ID",
                 source_id_groups)

    print_groups("DUPLICATES BY APPLICATION URL",
                 url_groups)

    print_groups("POSSIBLE DUPLICATES BY COMPANY + TITLE + LOCATION",
                 detail_groups)


if __name__ == "__main__":
    audit_duplicates()
