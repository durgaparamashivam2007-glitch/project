import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

# Fixed Project Scope (Day 1 - PS 07)
BOARD_NAME = "Tamil Nadu State Board (Samacheer Kalvi)"
ALLOWED_CLASSES = ["Class 10", "Class 12"]
ALLOWED_MEDIUMS = ["English"]
CLASS_10_SUBJECTS = ["Tamil", "English", "Mathematics", "Science", "Social Science"]
ALLOWED_SUBJECTS = ["Tamil", "English", "Mathematics", "Science", "Social Science"]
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
    "System Administrator",
    "Platform Admin",
    "School Admin",
    "Teacher",
    "HOD",
]
SCHOOL_SCOPED_ROLES = {"School Admin", "Teacher", "HOD"}

# Upload subdirectories for issues & syllabuses
ISSUE_SCREENSHOTS_DIR = (BACKEND_DIR / "uploads" / "issue_screenshots").resolve()
SYLLABUS_UPLOAD_DIR = (BACKEND_DIR / "uploads" / "syllabuses").resolve()
ISSUE_SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
SYLLABUS_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# AI Provider configuration (kept strictly in backend env variables; Gemini is primary)
AI_PROVIDER = os.getenv("AI_PROVIDER", "gemini").strip().lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()

# File upload configuration
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "20"))
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

# Default Syllabus upload size limit (configurable at runtime by System Administrator)
DEFAULT_SYLLABUS_MAX_FILE_SIZE_MB = int(os.getenv("SYLLABUS_MAX_FILE_SIZE_MB", "50"))
MIN_SYLLABUS_MAX_FILE_SIZE_MB = 1
MAX_SYLLABUS_CONFIG_CEILING_MB = 500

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
