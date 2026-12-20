import os
import sys
from pathlib import Path
import pytest

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
TEST_DB_PATH = TESTS_DIR / "test_suite_ps07.db"
TEST_UPLOAD_DIR = TESTS_DIR / "test_suite_uploads"

os.environ["DB_TYPE"] = "sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["UPLOAD_DIR"] = str(TEST_UPLOAD_DIR)
os.environ["JWT_SECRET_KEY"] = "test-suite-secret-key-for-ps07-hmac-sha256-32bytes"

sys.path.insert(0, str(BACKEND_DIR))

from app.database import Base, engine  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def manage_test_session_artifacts():
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    TEST_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)

    yield

    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    if TEST_UPLOAD_DIR.exists():
        for item in TEST_UPLOAD_DIR.iterdir():
            if item.is_file():
                item.unlink()
        TEST_UPLOAD_DIR.rmdir()
