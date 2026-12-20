import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

# Fixed Project Scope (Day 1 - PS 07)
BOARD_NAME = "Tamil Nadu State Board (Samacheer Kalvi)"
ALLOWED_CLASSES = ["Class 10", "Class 12"]
ALLOWED_MEDIUMS = ["English"]
ALLOWED_SUBJECTS = ["Mathematics", "Science", "Social Science", "English"]
ALLOWED_ACADEMIC_YEARS = ["2024-2025", "2025-2026", "2026-2027"]
ALLOWED_EXAM_TYPES = [
    "Quarterly",
    "Half Yearly",
    "Revision Test",
    "Model Exam",
    "Annual / Public Exam",
]
MAX_PARTICIPATING_SCHOOLS = 3

# Exact paper status workflow sequence
PAPER_STATUSES = [
    "Uploaded",
    "Processing",
    "In review",
    "Approved",
    "Rejected",
]

# Supported user roles
USER_ROLES = [
    "Platform Admin",
    "School Admin",
    "Teacher",
    "HOD",
]
SCHOOL_SCOPED_ROLES = {"School Admin", "Teacher", "HOD"}

# File upload configuration
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "20"))
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

_upload_dir_env = os.getenv("UPLOAD_DIR", "uploads")
UPLOAD_DIR = (BACKEND_DIR / _upload_dir_env).resolve()
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Security & Auth configuration
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-only-insecure-fallback-change-me")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "480"))

# CORS configuration
_cors_raw = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
CORS_ORIGINS = [origin.strip() for origin in _cors_raw.split(",") if origin.strip()]
