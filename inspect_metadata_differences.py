
import csv
import chromadb
from pathlib import Path

base = Path.cwd()

original_client = chromadb.PersistentClient(
    path=str(base / "vector_db")
)

test_client = chromadb.PersistentClient(
    path=str(base / "vector_db_step6_test")
)

original = original_client.get_collection("job_embeddings")
test = test_client.get_collection("job_embeddings")

original_data = original.get(
    include=["metadatas", "documents"]
)

test_data = test.get(
    include=["metadatas", "documents"]
)

original_map = {
    vector_id: i
    for i, vector_id in enumerate(original_data["ids"])
}

test_map = {
    vector_id: i
    for i, vector_id in enumerate(test_data["ids"])
}

with open(
    base / "job_id_mapping_audit.csv",
    newline="",
    encoding="utf-8-sig"
) as f:
    mappings = list(csv.DictReader(f))

metadata_differences = []
missing_test_vectors = []

for row in mappings:
    original_id = row["VectorID"]
    rowid = int(row["SQLiteRowID"])
    test_id = f"job_KAGGLE-{rowid:06d}"

    if original_id not in original_map:
        continue

    if test_id not in test_map:
        missing_test_vectors.append(test_id)
        continue

    original_metadata = original_data["metadatas"][
        original_map[original_id]
    ]

    test_metadata = test_data["metadatas"][
        test_map[test_id]
    ]

    if original_metadata != test_metadata:
        metadata_differences.append(
            (
                original_id,
                test_id,
                original_metadata,
                test_metadata
            )
        )

print("\n========== METADATA DIFFERENCE AUDIT ==========")
print("Mappings checked:", len(mappings))
print("Metadata differences:", len(metadata_differences))
print("Missing test vectors:", len(missing_test_vectors))

print("\nFirst 10 metadata differences:")

for item in metadata_differences[:10]:
    print("\nOriginal ID:", item[0])
    print("Test ID:", item[1])
    print("Original metadata:", item[2])
    print("Test metadata:", item[3])

print("\nMissing vectors:", missing_test_vectors[:10])

print("\n========== AUDIT COMPLETE ==========")
