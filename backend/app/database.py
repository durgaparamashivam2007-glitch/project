import os
from urllib.parse import quote_plus
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import BACKEND_DIR

DB_TYPE = os.getenv("DB_TYPE", "mysql").strip().lower()


def build_database_url() -> str:
    """Build SQLAlchemy database URL from environment variables."""
    explicit_url = os.getenv("DATABASE_URL", "").strip()
    if explicit_url:
        return explicit_url

    if DB_TYPE == "sqlite":
        sqlite_path = os.getenv("SQLITE_DB_PATH", "./ps07_local_dev.db").strip()
        resolved = (BACKEND_DIR / sqlite_path).resolve()
        return f"sqlite:///{resolved.as_posix()}"

    db_host = os.getenv("DB_HOST", "localhost").strip()
    db_port = os.getenv("DB_PORT", "3306").strip()
    db_user = quote_plus(os.getenv("DB_USER", "root").strip())
    db_password = quote_plus(os.getenv("DB_PASSWORD", ""))
    db_name = os.getenv("DB_NAME", "ps07_question_papers").strip()
    return f"mysql+pymysql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}?charset=utf8mb4"


DATABASE_URL = build_database_url()

engine_kwargs = {"pool_pre_ping": True}
if DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}

engine = create_engine(DATABASE_URL, **engine_kwargs)

if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _configure_sqlite_pragmas(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA busy_timeout=30000;")
        cursor.close()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency that yields a database session and closes it safely."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _ensure_day2_columns() -> None:
    """
    Safely add Day 2 OCR extraction columns to existing databases (SQLite & MySQL)
    without dropping or losing Day 1 records.
    """
    inspector = inspect(engine)
    dialect = engine.dialect.name
    bool_type = "TINYINT(1)" if dialect == "mysql" else "BOOLEAN"
    datetime_type = "DATETIME"

    migrations = {
        "users": [
            ("phone_number", "VARCHAR(30)"),
            ("pending_email", "VARCHAR(255)"),
            ("email_verify_token", "VARCHAR(128)"),
            ("email_verify_expires_at", datetime_type),
        ],
        "question_papers": [
            ("group_id", "INTEGER"),
            ("group_name", "VARCHAR(150)"),
            ("subject_id", "INTEGER"),
            ("is_deleted", f"{bool_type} DEFAULT 0"),
            ("deleted_by", "INTEGER"),
            ("deleted_at", datetime_type),
            ("pdf_type", "VARCHAR(30)"),
            ("page_count", "INTEGER"),
            ("ocr_engine", "VARCHAR(150)"),
            ("math_engine", "VARCHAR(150)"),
            ("extraction_status", "VARCHAR(30) DEFAULT 'Pending'"),
            ("extraction_error", "TEXT"),
            ("raw_extracted_text", "TEXT"),
            ("extracted_at", datetime_type),
        ],
        "extracted_questions": [
            ("order_index", "INTEGER DEFAULT 0"),
            ("page_number", "INTEGER"),
            ("section_name", "VARCHAR(100)"),
            ("subquestions_json", "TEXT"),
            ("options_json", "TEXT"),
            ("has_or_alternative", f"{bool_type} DEFAULT 0"),
            ("or_alternative_text", "TEXT"),
            ("math_expressions_json", "TEXT"),
            ("extraction_source", "VARCHAR(60)"),
            ("verification_flag", "VARCHAR(20) DEFAULT 'Clear'"),
            ("doubtful_reasons_json", "TEXT"),
            ("teacher_verified_by", "INTEGER"),
            ("teacher_verified_at", datetime_type),
            ("teacher_verification_note", "TEXT"),
            ("removed_from_bank", f"{bool_type} DEFAULT 0"),
            ("removed_from_bank_by", "INTEGER"),
            ("removed_from_bank_at", datetime_type),
            ("removed_from_bank_reason", "TEXT"),
            ("submitted_by", "INTEGER"),
            ("submitted_at", datetime_type),
        ],
        "syllabuses": [
            ("group_id", "INTEGER"),
            ("group_name", "VARCHAR(150)"),
            ("subject_id", "INTEGER"),
        ],
        "blueprints": [
            ("group_id", "INTEGER"),
            ("group_name", "VARCHAR(150)"),
            ("subject_id", "INTEGER"),
        ],
        "generated_question_papers": [
            ("generation_mode", "VARCHAR(30) DEFAULT 'question_bank'"),
            ("syllabus_id", "INTEGER"),
            ("blueprint_id", "INTEGER"),
            ("group_id", "INTEGER"),
            ("group_name", "VARCHAR(150)"),
            ("subject_id", "INTEGER"),
            ("paper_status", "VARCHAR(30) DEFAULT 'Draft'"),
            ("ai_provider", "VARCHAR(80)"),
            ("source_previous_paper_ids_json", "TEXT"),
            ("submitted_by", "INTEGER"),
            ("submitted_at", datetime_type),
            ("hod_decision_by", "INTEGER"),
            ("hod_decision_at", datetime_type),
            ("hod_comment", "TEXT"),
        ],
    }

    with engine.begin() as conn:
        for table_name, columns in migrations.items():
            if not inspector.has_table(table_name):
                continue
            existing = {col["name"] for col in inspector.get_columns(table_name)}
            for col_name, col_def in columns:
                if col_name not in existing:
                    conn.execute(
                        text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}")
                    )


def init_db() -> None:
    """Create database tables defined in SQLAlchemy models and apply safe column additions."""
    from app import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    _ensure_day2_columns()


def check_db_connection() -> dict:
    """Verify database connectivity and report dialect information."""
    dialect = engine.dialect.name
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"connected": True, "dialect": dialect, "detail": f"Connected via {dialect}"}
    except Exception as exc:
        return {"connected": False, "dialect": dialect, "detail": str(exc)}
