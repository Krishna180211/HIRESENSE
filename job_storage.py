import hashlib
from datetime import datetime, timezone

from project_paths import get_postgres_connection


def generate_job_id(source, external_id):
    """
    Generate a stable ID for an external job.
    """
    raw_id = f"{source}:{external_id}"

    hashed = hashlib.sha256(
        raw_id.encode("utf-8")
    ).hexdigest()[:16]

    return f"LIVE-{hashed}"


def save_jobs(jobs, database_path=None):
    """
    Insert new external jobs or update existing PostgreSQL records.

    database_path is retained only to provide a clear error for
    outdated SQLite callers.
    """
    if database_path is not None:
        raise ValueError(
            "database_path is no longer supported. "
            "Job storage now uses PostgreSQL."
        )

    conn = get_postgres_connection()

    inserted = 0
    updated = 0
    skipped = 0

    current_time = datetime.now(timezone.utc).isoformat()

    try:
        for job in jobs:
            source = str(job.get("source", "")).strip()
            external_id = str(job.get("external_id", "")).strip()
            title = str(job.get("title", "")).strip()

            if not source or not external_id or not title:
                skipped += 1
                continue

            job_id = generate_job_id(source, external_id)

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

            existing = conn.execute("""
                SELECT "JobID"
                FROM job_descriptions
                WHERE "Source" = %s AND "ExternalID" = %s
            """, (source, external_id)).fetchone()

            if existing:
                conn.execute("""
                    UPDATE job_descriptions
                    SET
                        "Title" = %s,
                        "ExperienceLevel" = COALESCE(NULLIF(%s, ''), "ExperienceLevel"),
                        "YearsOfExperience" = COALESCE(NULLIF(%s, ''), "YearsOfExperience"),
                        "Skills" = COALESCE(NULLIF(%s, ''), "Skills"),
                        "Responsibilities" = COALESCE(NULLIF(%s, ''), "Responsibilities"),
                        "Keywords" = CASE
                            WHEN %s = 'Jooble' THEN %s
                            ELSE COALESCE(NULLIF(%s, ''), "Keywords")
                        END,
                        "Company" = COALESCE(NULLIF(%s, ''), "Company"),
                        "Location" = COALESCE(NULLIF(%s, ''), "Location"),
                        "JobType" = COALESCE(NULLIF(%s, ''), "JobType"),
                        "ApplicationURL" = COALESCE(NULLIF(%s, ''), "ApplicationURL"),
                        "PostedDate" = COALESCE(NULLIF(%s, ''), "PostedDate"),
                        "LastVerified" = %s,
                        "IsActive" = 1
                    WHERE "Source" = %s AND "ExternalID" = %s
                """, (
                    values["Title"],
                    values["ExperienceLevel"],
                    values["YearsOfExperience"],
                    values["Skills"],
                    values["Responsibilities"],
                    source,
                    values["Keywords"],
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
                conn.execute("""
                    INSERT INTO job_descriptions (
                        "JobID",
                        "Title",
                        "ExperienceLevel",
                        "YearsOfExperience",
                        "Skills",
                        "Responsibilities",
                        "Keywords",
                        "Source",
                        "ExternalID",
                        "Company",
                        "Location",
                        "JobType",
                        "ApplicationURL",
                        "PostedDate",
                        "LastVerified",
                        "IsActive"
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s, %s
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

    print("PostgreSQL job storage completed.")
    print("Inserted:", inserted)
    print("Updated:", updated)
    print("Skipped:", skipped)

    return result
