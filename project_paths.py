
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

ARCHIVE_DIR = BASE_DIR / "archive"

# Main database
MAIN_DB_PATH = (
    ARCHIVE_DIR / "jobs_database.db"
)

# Isolated development database
TEST_DB_PATH = (
    ARCHIVE_DIR / "jobs_database_step6_test.db"
)

# Vector databases
MAIN_VECTOR_DB_PATH = BASE_DIR / "vector_db"

TEST_VECTOR_DB_PATH = (
    BASE_DIR / "vector_db_step6_test"
)
