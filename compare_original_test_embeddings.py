
import csv
import chromadb
from pathlib import Path

base = Path.cwd()

# Open both ChromaDB databases
original_client = chromadb.PersistentClient(
    path=str(base / "vector_db")
)

test_client = chromadb.PersistentClient(
    path=str(base / "vector_db_step6_test")
)

original = original_client.get_collection("job_embeddings")
test = test_client.get_collection("job_embeddings")

# Retrieve all original and test records
original_data = original.get(
    include=["documents", "embeddings"]
)

test_data = test.get(
    include=["documents", "embeddings"]
)

# Build lookup dictionaries
original_map = {
    vector_id: i
    for i, vector_id in enumerate(original_data["ids"])
}

test_map = {
    vector_id: i
    for i, vector_id in enumerate(test_data["ids"])
}

# Read validated mapping
with open(
    base / "job_id_mapping_audit.csv",
    newline="",
    encoding="utf-8-sig"
) as f:
    mappings = list(csv.DictReader(f))

exact_embeddings = 0
different_embeddings = 0
different_documents = 0
missing_test_vectors = []

embedding_examples = []
document_examples = []

# Compare using the validated SQLite RowID mapping
for row in mappings:

    original_id = row["VectorID"]
    rowid = int(row["SQLiteRowID"])

    test_id = f"job_KAGGLE-{rowid:06d}"

    if original_id not in original_map:
        continue

    if test_id not in test_map:
        missing_test_vectors.append(test_id)
        continue

    i = original_map[original_id]
    j = test_map[test_id]

    original_embedding = list(
        original_data["embeddings"][i]
    )

    test_embedding = list(
        test_data["embeddings"][j]
    )

    if original_embedding == test_embedding:
        exact_embeddings += 1
    else:
        different_embeddings += 1

        if len(embedding_examples) < 10:
            embedding_examples.append(
                (original_id, test_id)
            )

    original_document = original_data["documents"][i]
    test_document = test_data["documents"][j]

    if original_document != test_document:
        different_documents += 1

        if len(document_examples) < 10:
            document_examples.append(
                (original_id, test_id)
            )

print("\n========== ORIGINAL VS TEST EMBEDDINGS ==========")

print("Original Kaggle vectors:", len(mappings))
print("Exact embedding matches:", exact_embeddings)
print("Different embeddings:", different_embeddings)
print("Different documents:", different_documents)
print("Missing test vectors:", len(missing_test_vectors))

print("\nEmbedding mismatch examples:")
for item in embedding_examples:
    print(item)

print("\nDocument mismatch examples:")
for item in document_examples:
    print(item)

print("\nMissing vector examples:", missing_test_vectors[:10])

print("\n========== COMPARISON COMPLETE ==========")
