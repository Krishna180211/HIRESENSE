import chromadb
import numpy as np
from collections import defaultdict

TEST_PATH = "./vector_db_step6_test"

BACKUPS = [
    "./vector_db_step6_pre_quality_backup",
    "./vector_db_step6_pre_vector_sync_backup",
]

def load_live(path):
    client = chromadb.PersistentClient(path=path)
    collection = client.get_collection("job_embeddings")

    data = collection.get(
        include=["documents", "metadatas", "embeddings"]
    )

    records = defaultdict(list)

    for i, metadata in enumerate(data["metadatas"]):
        if metadata and str(metadata.get("db_job_id", "")).startswith("LIVE-"):
            records[metadata["db_job_id"]].append({
                "id": data["ids"][i],
                "document": data["documents"][i],
                "metadata": metadata,
                "embedding": data["embeddings"][i]
            })

    return records


test = load_live(TEST_PATH)

print("\nTEST LIVE VECTORS:", len(test))

for backup_path in BACKUPS:
    original = load_live(backup_path)

    missing = sorted(set(original) - set(test))
    extra = sorted(set(test) - set(original))

    id_errors = []
    document_errors = []
    metadata_errors = []
    embedding_errors = []

    duplicate_original = [
        k for k, v in original.items() if len(v) != 1
    ]
    duplicate_test = [
        k for k, v in test.items() if len(v) != 1
    ]

    for job_id in sorted(set(original) & set(test)):
        if len(original[job_id]) != 1 or len(test[job_id]) != 1:
            continue

        a = original[job_id][0]
        b = test[job_id][0]

        if a["id"] != b["id"]:
            id_errors.append(job_id)

        if a["document"] != b["document"]:
            document_errors.append(job_id)

        if a["metadata"] != b["metadata"]:
            metadata_errors.append(job_id)

        if not np.array_equal(
            np.asarray(a["embedding"]),
            np.asarray(b["embedding"])
        ):
            embedding_errors.append(job_id)

    print("\n======================================")
    print("BACKUP:", backup_path)
    print("Original live vectors:", len(original))
    print("Test live vectors:", len(test))
    print("Missing:", len(missing))
    print("Extra:", len(extra))
    print("Duplicate original IDs:", len(duplicate_original))
    print("Duplicate test IDs:", len(duplicate_test))
    print("Vector ID mismatches:", len(id_errors))
    print("Document mismatches:", len(document_errors))
    print("Metadata mismatches:", len(metadata_errors))
    print("Embedding mismatches:", len(embedding_errors))

    passed = (
        len(original) == 101
        and len(test) == 101
        and not missing
        and not extra
        and not duplicate_original
        and not duplicate_test
        and not id_errors
        and not document_errors
        and not metadata_errors
        and not embedding_errors
    )

    print("RESULT:", "PASS" if passed else "NEEDS INVESTIGATION")
