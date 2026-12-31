import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

ARCHIVE_DIR = BASE_DIR / "archive"

MAIN_DB_PATH = ARCHIVE_DIR / "jobs_database.db"
TEST_DB_PATH = ARCHIVE_DIR / "jobs_database_step6_test.db"

MAIN_VECTOR_DB_PATH = BASE_DIR / "vector_db"
TEST_VECTOR_DB_PATH = BASE_DIR / "vector_db_step6_test"

VECTOR_DB_PATH = Path(
    os.getenv("HIRESENSE_VECTOR_DB_PATH", str(TEST_VECTOR_DB_PATH))
).expanduser()
if not VECTOR_DB_PATH.is_absolute():
    VECTOR_DB_PATH = BASE_DIR / VECTOR_DB_PATH


def get_postgres_connection():
    required = [
        "PGHOST",
        "PGDATABASE",
        "PGUSER",
        "PGPASSWORD"
    ]

    missing = [
        key for key in required
        if not os.getenv(key)
    ]

    if missing:
        raise RuntimeError(
            "Missing PostgreSQL settings in .env: "
            + ", ".join(missing)
        )

    return psycopg.connect(
        host=os.getenv("PGHOST"),
        port=int(os.getenv("PGPORT", "5432")),
        dbname=os.getenv("PGDATABASE"),
        user=os.getenv("PGUSER"),
        password=os.getenv("PGPASSWORD"),
        sslmode=os.getenv("PGSSLMODE", "verify-full"),
        sslrootcert=os.getenv(
            "PGSSLROOTCERT",
            str(BASE_DIR / "certs" / "prod-ca-2021.crt")
        )
    )
