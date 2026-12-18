
import sqlite3
import shutil
import tempfile
from pathlib import Path

from job_storage import save_jobs
from project_paths import TEST_DB_PATH
import job_storage

print("JOB STORAGE FILE:", job_storage.__file__)

def test_preservation():

    with tempfile.TemporaryDirectory() as temp:

        test_db = Path(temp) / "test.db"

        shutil.copy2(TEST_DB_PATH, test_db)

        initial_job = {
            "source": "StorageTest",
            "external_id": "preservation-001",
            "title": "Python Developer",
            "company": "Test Technologies",
            "location": "Chennai",
            "job_type": "Internship",
            "skills": "Python, SQL",
            "description": "Develop backend applications.",
            "application_url": "https://example.com/test"
        }

        # Insert complete job.
        save_jobs([initial_job], str(test_db))

        # Fetch same job with missing optional fields.
        updated_job = {
            "source": "StorageTest",
            "external_id": "preservation-001",
            "title": "Python Developer",
            "company": "",
            "location": "",
            "job_type": "",
            "skills": "",
            "description": "",
            "application_url": ""
        }

        # Update existing record.
        save_jobs([updated_job], str(test_db))
        conn = sqlite3.connect(test_db)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT Company, Location, JobType, Skills
            FROM job_descriptions
            WHERE Source = 'StorageTest'
            AND ExternalID = 'preservation-001'
        """)

        print("AFTER INSERT:", cursor.fetchone())

        conn.close()
        conn = sqlite3.connect(test_db)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT Company, Location, JobType, Skills
            FROM job_descriptions
            WHERE Source = 'StorageTest'
              AND ExternalID = 'preservation-001'
        """)

        result = cursor.fetchone()

        conn.close()

        expected = (
            "Test Technologies",
            "Chennai",
            "Internship",
            "Python, SQL"
        )

        assert result == expected, (
            f"Existing information was overwritten: {result}"
        )

        print("\nStorage preservation test PASSED!")


if __name__ == "__main__":
    test_preservation()
