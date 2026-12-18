import chromadb
import numpy as np
from collections import defaultdict

ORIGINAL_PATH = "./vector_db"
TEST_PATH = "./vector_db_step6_test"
COLLECTION_NAME = "job_embeddings"


def get_live_records(path):
    client = chromadb.PersistentClient(path=path)
    collection = client.get_collection(name=COLLECTION_NAME)

    records = collection.get(
        include=["embeddings", "documents", "metadatas"]
    )

    live = defaultdict(list)

    for i, metadata in enumerate(records["metadatas"]):
        if metadata and str(
            metadata.get("db_job_id", "")
        ).startswith("LIVE-"):

            live[metadata["db_job_id"]].append({
                "id": records["ids"][i],
                "document": records["documents"][i],
                "metadata": metadata,
                "embedding": records["embeddings"][i]
            })

    return collection.count(), live


print("\n========== LIVE VECTOR COMPARISON ==========")

original_count, original = get_live_records(ORIGINAL_PATH)
test_count, test = get_live_records(TEST_PATH)

print("Original total vectors:", original_count)
print("Test total vectors:", test_count)
print("Original live vectors:", len(original))
print("Test live vectors:", len(test))

original_duplicates = [
    k for k, v in original.items() if len(v) != 1
]
test_duplicates = [
    k for k, v in test.items() if len(v) != 1
]

missing = sorted(set(original) - set(test))
extra = sorted(set(test) - set(original))

id_mismatches = []
embedding_mismatches = []
document_mismatches = []
metadata_mismatches = []

for job_id in sorted(set(original) & set(test)):

    if len(original[job_id]) != 1 or len(test[job_id]) != 1:
        continue

    a = original[job_id][0]
    b = test[job_id][0]

    if a["id"] != b["id"]:
        id_mismatches.append(job_id)

    if not np.array_equal(
        np.asarray(a["embedding"]),
        np.asarray(b["embedding"])
    ):
        embedding_mismatches.append(job_id)

    if a["document"] != b["document"]:
        document_mismatches.append(job_id)

    if a["metadata"] != b["metadata"]:
        metadata_mismatches.append(job_id)

print("\n========== RESULTS ==========")
print("Missing live vectors:", len(missing))
print("Extra live vectors:", len(extra))
print("Duplicate original IDs:", len(original_duplicates))
print("Duplicate test IDs:", len(test_duplicates))
print("Vector ID mismatches:", len(id_mismatches))
print("Embedding mismatches:", len(embedding_mismatches))
print("Document mismatches:", len(document_mismatches))
print("Metadata mismatches:", len(metadata_mismatches))

print("\nMissing examples:", missing[:5])
print("Embedding mismatch examples:", embedding_mismatches[:5])
print("Metadata mismatch examples:", metadata_mismatches[:5])

passed = (
    len(original) == 101
    and len(test) == 101
    and not missing
    and not extra
    and not original_duplicates
    and not test_duplicates
    and not id_mismatches
    and not embedding_mismatches
    and not document_mismatches
    and not metadata_mismatches
)

print("\n========== FINAL STATUS ==========")
print("LIVE VECTOR PRESERVATION:", "PASS" if passed else "FAIL")
