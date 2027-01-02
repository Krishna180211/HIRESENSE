import os
import json
from datetime import datetime, timezone

from project_paths import BASE_DIR, VECTOR_DB_PATH as CONFIGURED_VECTOR_DB_PATH, get_postgres_connection
from adzuna_fetcher import fetch_adzuna_jobs
from jooble_fetcher import fetch_jooble_jobs
from arbeitnow_fetcher import fetch_arbeitnow_jobs
from ashby_fetcher import fetch_ashby_jobs
from greenhouse_fetcher import fetch_greenhouse_jobs
from lever_fetcher import fetch_lever_jobs
from job_storage import save_jobs
from sync_job_indexes import sync_job_indexes
import duplicate_detector


VECTOR_DB_PATH = str(CONFIGURED_VECTOR_DB_PATH)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def fetch_all_sources():
    cities = [
        "Chennai",
        "Bengaluru",
        "Hyderabad",
        "Mumbai",
        "Pune",
        "Delhi",
        "Nellore"
    ]

    queries = [
        "Python Developer",
        "Software Developer",
        "AI Engineer",
        "Web Developer"
    ]

    results = {}
    all_jobs = []

    for city in cities:
        for query in queries:
            for source_name, fetcher in [
                ("Adzuna", fetch_adzuna_jobs),
                ("Jooble", fetch_jooble_jobs)
            ]:
                key = f"{source_name}_{city}_{query}"
                print(f"\\nFetching {key}...")

                try:
                    jobs = fetcher(
                        query=query,
                        location=city,
                        max_pages=1,
                        results_per_page=10
                    )

                    if not isinstance(jobs, list):
                        raise ValueError("Fetcher did not return a job list.")

                    results[key] = {
                        "status": "success",
                        "fetched": len(jobs),
                        "error": None
                    }

                    all_jobs.extend(jobs)
                    print(f"{key}: {len(jobs)} jobs.")

                except Exception as error:
                    results[key] = {
                        "status": "failed",
                        "fetched": 0,
                        "error": type(error).__name__
                    }
                    print(f"{key} failed: {type(error).__name__}")

    additional_sources = {
        "Arbeitnow": lambda: fetch_arbeitnow_jobs(
            query="Python",
            max_pages=1
        ),
        "Ashby": lambda: fetch_ashby_jobs(
            board="openai",
            query=None,
            max_results=100
        ),
        "Greenhouse": lambda: fetch_greenhouse_jobs(
            board_token="stripe",
            query=None,
            max_results=100
        ),
        "Lever": lambda: fetch_lever_jobs(
            site="palantir",
            query=None,
            max_results=100
        )
    }

    for source_name, fetch_function in additional_sources.items():
        print(f"\\nFetching {source_name}...")

        try:
            jobs = fetch_function()

            if not isinstance(jobs, list):
                raise ValueError("Fetcher did not return a job list.")

            results[source_name] = {
                "status": "success",
                "fetched": len(jobs),
                "error": None
            }

            all_jobs.extend(jobs)
            print(f"{source_name}: {len(jobs)} jobs.")

        except Exception as error:
            results[source_name] = {
                "status": "failed",
                "fetched": 0,
                "error": type(error).__name__
            }
            print(f"{source_name} failed: {type(error).__name__}")

    return all_jobs, results


def record_refresh(status, source_results, storage_result, error=None):
    with get_postgres_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO refresh_runs (
                    "StartedAt",
                    "FinishedAt",
                    "Status",
                    "SourceResults",
                    "Inserted",
                    "Updated",
                    "Skipped",
                    "Error"
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                STARTED_AT,
                utc_now(),
                status,
                json.dumps(source_results),
                storage_result.get("inserted", 0),
                storage_result.get("updated", 0),
                storage_result.get("skipped", 0),
                error
            ))


def run_refresh():
    os.chdir(BASE_DIR)

    print("\n======================================")
    print("HIRESENSE AUTOMATED JOB REFRESH")
    print("======================================")
    print("Database: PostgreSQL")
    print("Vector database:", VECTOR_DB_PATH)
    print("Started:", STARTED_AT)

    source_results = {}
    storage_result = {
        "inserted": 0,
        "updated": 0,
        "skipped": 0
    }

    try:
        all_jobs, source_results = fetch_all_sources()

        successful_sources = sum(
            result["status"] == "success"
            for result in source_results.values()
        )

        failed_sources = sum(
            result["status"] == "failed"
            for result in source_results.values()
        )

        if successful_sources == 0:
            raise RuntimeError("All job source requests failed. No data was changed.")

        if all_jobs:
            print(f"\nTotal fetched jobs: {len(all_jobs)}")

            storage_result = save_jobs(all_jobs)

            print("\nRunning PostgreSQL duplicate detection...")
            duplicate_detector.detect_duplicates()

            print("\nSynchronizing ChromaDB and PostgreSQL indexes...")
            sync_job_indexes(vector_db_path=VECTOR_DB_PATH)

        else:
            print("\nNo jobs returned by successful sources.")
            print("Existing job records will remain unchanged.")

        status = "PARTIAL" if failed_sources else "SUCCESS"

        record_refresh(
            status,
            source_results,
            storage_result
        )

        print("\n======================================")
        print("REFRESH COMPLETED")
        print("======================================")
        print("Status:", status)
        print("Successful sources:", successful_sources)
        print("Failed sources:", failed_sources)
        print("Inserted:", storage_result["inserted"])
        print("Updated:", storage_result["updated"])
        print("Skipped:", storage_result["skipped"])

    except Exception as error:
        print("\nREFRESH FAILED:", type(error).__name__)

        try:
            record_refresh(
                "FAILED",
                source_results,
                storage_result,
                type(error).__name__
            )
            print("Failure recorded in PostgreSQL.")
        except Exception as logging_error:
            print("Could not record refresh failure:", type(logging_error).__name__)

        raise


STARTED_AT = utc_now()


if __name__ == "__main__":
    run_refresh()
