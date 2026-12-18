
from datasetrag import query_rag_system_dynamic

from project_paths import (
    TEST_DB_PATH,
    TEST_VECTOR_DB_PATH
)

DB_PATH = str(TEST_DB_PATH)
VECTOR_PATH = str(TEST_VECTOR_DB_PATH)


def run_test(title, **filters):

    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)

    jobs = query_rag_system_dynamic(
        user_prompt="Python developer",
        top_k=5,
        database_path=DB_PATH,
        vector_database_path=VECTOR_PATH,
        **filters
    )
    if filters.get("job_type") == "Internship":
        for job in jobs:
            assert job.get("JobType", "").strip().lower() == "internship", (
                f"Incorrect job returned: {job.get('Title')} "
                f"({job.get('JobType')})"
            )

        print("\nInternship filter validation: PASSED")

    if not jobs:
        print("No matching jobs found.")
        return

    for index, job in enumerate(jobs, start=1):

        print(f"\nJOB #{index}")
        print("Title:", job.get("Title"))
        print("Company:", job.get("Company"))
        print("Location:", job.get("Location"))
        print("Job Type:", job.get("JobType"))
        print("Experience:", job.get("ExperienceLevel"))
        print("Source:", job.get("Source"))


# Test 1: Chennai jobs
run_test(
    "CHENNAI JOBS",
    location="Chennai"
)

# Test 2: Chennai internships
run_test(
    "CHENNAI INTERNSHIPS",
    location="Chennai",
    job_type="Internship"
)

# Test 3: Jooble jobs
run_test(
    "JOOBLE JOBS",
    source="Jooble"
)

# Test 4: Fresher jobs
run_test(
    "FRESHER JOBS",
    experience_level="Fresher"
)

# Test 5: Hyderabad jobs
run_test(
    "HYDERABAD JOBS",
    location="Hyderabad"
)
