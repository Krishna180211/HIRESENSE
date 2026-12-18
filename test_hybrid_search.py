
import sqlite3

from datasetrag import query_rag_system_dynamic


TEST_DB = "archive/jobs_database_step6_test.db"
TEST_VECTOR_DB = "./vector_db_step6_test"


queries = [
    "Python developer",
    "Python backend developer",
    "AI software developer",
    "Python Developer Chennai",
    "Software Developer India",
    "Python Internship Chennai",
    "AI Software Developer prettyTELCO"
]


for query in queries:

    print("\n" + "=" * 60)
    print("SEARCH QUERY:", query)
    print("=" * 60)

    results = query_rag_system_dynamic(
        user_prompt=query,
        top_k=5,
        database_path=TEST_DB,
        vector_database_path=TEST_VECTOR_DB
    )

    if not results:
        print("No matching jobs found.")
        continue

    for index, job in enumerate(results, start=1):

        print(f"\nJOB #{index}")
        print("Job ID:", job.get("JobID"))
        print("Title:", job.get("Title"))
        print("Company:", job.get("Company"))
        print("Location:", job.get("Location"))
        print("Source:", job.get("Source"))
        print("Job Type:", job.get("JobType"))
        print("Application URL:", job.get("ApplicationURL"))
