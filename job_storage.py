
import sqlite3
import hashlib
from datetime import datetime, timezone
from project_paths import TEST_DB_PATH

DB_PATH = str(TEST_DB_PATH)

def generate_job_id(source, external_id):
    """
    Generate a stable ID for an external job.
    The same source and external ID always produce the same JobID.
    """
    raw_id = f"{source}:{external_id}"

    hashed = hashlib.sha256(
        raw_id.encode("utf-8")
    ).hexdigest()[:16]

    return f"LIVE-{hashed}"

def save_jobs(jobs, database_path=DB_PATH):
    """
    Insert new external jobs or update existing ones.
    Every job must contain:
        source
        external_id
        title

    Other fields are optional.
    """
    conn = sqlite3.connect(database_path)
    cursor = conn.cursor()
    inserted = 0
    updated = 0
    skipped = 0
    current_time = datetime.now(
        timezone.utc
    ).isoformat()
    try:
        for job in jobs:
            source = str(
                job.get("source", "")
            ).strip()
            external_id = str(
                job.get("external_id", "")
            ).strip()

            title = str(
                job.get("title", "")
            ).strip()
            # A stable external identifier is required.
            if not source or not external_id or not title:
                skipped += 1
                continue
            job_id = generate_job_id(
                source,
                external_id
            )
            def optional(key):
                return str(job.get(key) or "").strip()

            values = {
                "JobID": job_id,
                "Title": title,
                "ExperienceLevel": optional("experience_level"),
                "YearsOfExperience": optional("years_of_experience"),
                "Skills": optional("skills"),
                "Responsibilities": optional("description"),
                "Keywords": optional("keywords"),
                "Source": source,
                "ExternalID": external_id,
                "Company": optional("company"),
                "Location": optional("location"),
                "JobType": optional("job_type"),
                "ApplicationURL": optional("application_url"),
                "PostedDate": optional("posted_date"),
                "LastVerified": current_time,
                "IsActive": 1
            }
            cursor.execute("""
                SELECT JobID
                FROM job_descriptions
                WHERE Source = ? AND ExternalID = ?
            """, (source, external_id))
            existing = cursor.fetchone()
            if existing:
                cursor.execute("""
                    UPDATE job_descriptions
                    SET
                        Title = ?,
                        ExperienceLevel = COALESCE(NULLIF(?, ''), ExperienceLevel),
                        YearsOfExperience = COALESCE(NULLIF(?, ''), YearsOfExperience),
                        Skills = COALESCE(NULLIF(?, ''), Skills),
                        Responsibilities = COALESCE(NULLIF(?, ''), Responsibilities),
                        Keywords = COALESCE(NULLIF(?, ''), Keywords),
                        Company = COALESCE(NULLIF(?, ''), Company),
                        Location = COALESCE(NULLIF(?, ''), Location),
                        JobType = COALESCE(NULLIF(?, ''), JobType),
                        ApplicationURL = COALESCE(NULLIF(?, ''), ApplicationURL),
                        PostedDate = COALESCE(NULLIF(?, ''), PostedDate),
                        LastVerified = ?,
                        IsActive = 1
                    WHERE Source = ? AND ExternalID = ?
                """, (
                    values["Title"],
                    values["ExperienceLevel"],
                    values["YearsOfExperience"],
                    values["Skills"],
                    values["Responsibilities"],
                    values["Keywords"],
                    values["Company"],
                    values["Location"],
                    values["JobType"],
                    values["ApplicationURL"],
                    values["PostedDate"],
                    values["LastVerified"],
                    source,
                    external_id
                ))
                updated += 1
            else:
                cursor.execute("""
                    INSERT INTO job_descriptions (
                        JobID,
                        Title,
                        ExperienceLevel,
                        YearsOfExperience,
                        Skills,
                        Responsibilities,
                        Keywords,
                        Source,
                        ExternalID,
                        Company,
                        Location,
                        JobType,
                        ApplicationURL,
                        PostedDate,
                        LastVerified,
                        IsActive
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?
                    )
                """, tuple(values.values()))
                inserted += 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    result = {
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped
    }
    print("Job storage completed.")
    print("Inserted:", inserted)
    print("Updated:", updated)
    print("Skipped:", skipped)
    return result
