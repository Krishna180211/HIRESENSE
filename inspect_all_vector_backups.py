import chromadb
from pathlib import Path

VECTOR_DIRS = [
    "vector_db",
    "vector_db_step6_test",
    "vector_db_step6_test_backup_20261213_142051",
    "vector_db_step6_pre_quality_backup",
    "vector_db_step6_pre_vector_sync_backup",
    "vector_db_full_sync_test",
    "vector_db_stale_test",
]

COLLECTION_NAME = "job_embeddings"


def inspect_vector_db(path):
    print("\n" + "=" * 65)
    print("VECTOR DATABASE:", path)
    print("=" * 65)

    if not Path(path).exists():
        print("Folder not found.")
        return

    try:
        client = chromadb.PersistentClient(path=path)
        collection = client.get_collection(COLLECTION_NAME)

        total = collection.count()
        records = collection.get(include=["metadatas"])

        kaggle = 0
        live = 0
        other = 0
        missing_metadata = 0

        for metadata in records["metadatas"]:
            if not metadata:
                missing_metadata += 1
                continue

            job_id = str(metadata.get("db_job_id", ""))

            if job_id.startswith("KAGGLE-"):
                kaggle += 1
            elif job_id.startswith("LIVE-"):
                live += 1
            else:
                other += 1

        print("Total vectors:", total)
        print("Kaggle vectors:", kaggle)
        print("Live vectors:", live)
        print("Other vectors:", other)
        print("Missing metadata:", missing_metadata)

    except Exception as error:
        print("Inspection error:", error)


for directory in VECTOR_DIRS:
    inspect_vector_db(directory)