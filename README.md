# PS 07 – Board Question Paper Digitisation & Academic Content Governance

Day 1 Foundation for **Tamil Nadu State Board (Samacheer Kalvi)** question paper ingestion, role-based authentication, school-level data isolation, and validated file uploads.

---

## 1. Day 1 Scope & Fixed Project Parameters

- **Board:** Tamil Nadu State Board (Samacheer Kalvi)
- **Classes:** Class 10, Class 12
- **Medium:** English
- **Subjects:** Mathematics, Science, Social Science, English
- **Participating Schools:** Maximum 3 schools (each isolated by `school_id`)
- **Supported Upload Formats:** PDF, JPG, PNG (up to **20 MB**)
- **Paper Status Workflow:** `Uploaded` → `Processing` → `In review` → `Approved` → `Rejected` (Day 1 uploads start as `Uploaded`)

### Deferred to Upcoming Days (Not Implemented in Day 1)
- OCR processing (PaddleOCR) & mathematical extraction (Pix2Text)
- Question segmentation & AI chapter/topic classification
- Duplicate question detection
- Teacher review workflow & HOD approval workflow
- Question paper generation & PDF/DOCX export

---

## 2. Project Structure

```text
PS07_Question_Paper_Digitisation/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI application entry point & CORS setup
│   │   ├── config.py            # Environment & project scope constants
│   │   ├── database.py          # SQLAlchemy engine & MySQL/SQLite session management
│   │   ├── models.py            # SQLAlchemy ORM tables (schools, users, question_papers)
│   │   ├── schemas.py           # Pydantic request/response models
│   │   ├── routes/
│   │   │   ├── auth.py          # POST /api/auth/login, GET /api/auth/me
│   │   │   ├── papers.py        # Upload, list, detail, download, metadata APIs
│   │   │   └── platform.py      # Health, schools, and user directory APIs
│   │   └── services/
│   │       ├── auth_service.py  # bcrypt hashing, JWT tokens, school isolation checks
│   │       └── file_validation.py # Magic byte signatures, size limit, safe filenames
│   ├── tests/
│   │   └── test_day1_api.py     # Automated pytest API & file validation tests
│   ├── uploads/                 # Stored question papers (UUID filenames)
│   ├── .env                     # Local environment variables (gitignored)
│   ├── .env.example             # Sample configuration template
│   ├── mysql_schema.sql         # Reference MySQL DDL script
│   ├── requirements.txt         # Python dependencies
│   └── seed_dev_data.py         # Development-only database seeder
├── frontend/
│   ├── src/
│   │   ├── components/          # Sidebar layout, route guards, badges, details modal
│   │   ├── context/             # Authentication session & role routing state
│   │   ├── pages/               # Login, Dashboard, Upload, Uploaded Papers, Users, Settings
│   │   ├── services/            # Centralized REST & XHR upload API client
│   │   └── styles/              # Clean academic UI styling
│   ├── .env                     # Frontend API base URL
│   └── package.json             # React + Vite + React Router dependencies
└── README.md
```

---

## 3. Running the Project Step by Step (Beginner Guide)

### Step A: Start the Backend (FastAPI + Uvicorn)

Open a PowerShell terminal in `PS07_Question_Paper_Digitisation\backend`:

```powershell
# 1. Create a Python virtual environment (an isolated folder for project libraries)
python -m venv .venv

# 2. Install all backend Python libraries listed in requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. Seed sample development schools and 4 role accounts into the database
.\.venv\Scripts\python.exe seed_dev_data.py

# 4. Start the FastAPI server with auto-reload on port 8000
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- **Swagger API Documentation:** http://127.0.0.1:8000/docs
- **Health Check:** http://127.0.0.1:8000/api/health

### Step B: Start the Frontend (React + Vite)

Open a second PowerShell terminal in `PS07_Question_Paper_Digitisation\frontend`:

```powershell
# 1. Install JavaScript packages (React, React Router, Vite)
npm.cmd install

# 2. Start the local React development server on port 5173
npm.cmd run dev
```

*(Note: On Windows systems where PowerShell blocks `.ps1` scripts, use `npm.cmd` instead of `npm`.)*

Open your browser to **http://127.0.0.1:5173**.

---

## 4. Configuring MySQL Database

The backend is built with **SQLAlchemy** and **PyMySQL**.

1. Install MySQL Server 8.x and start the MySQL service.
2. Create the database and tables (optional if using SQLAlchemy auto-creation, or run `backend/mysql_schema.sql`):
   ```sql
   CREATE DATABASE ps07_question_papers CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
3. Update `backend/.env`:
   ```env
   DB_TYPE=mysql
   DB_HOST=localhost
   DB_PORT=3306
   DB_USER=your_mysql_username
   DB_PASSWORD=your_mysql_password
   DB_NAME=ps07_question_papers
   ```
4. Re-run `.\.venv\Scripts\python.exe seed_dev_data.py` to create the participating schools and user accounts in MySQL.

> **Local fallback note:** When `DB_TYPE=sqlite` is set in `backend/.env`, SQLAlchemy uses a local SQLite file (`ps07_local_dev.db`) so you can develop and test all features even before MySQL is installed on your machine.

---

## 5. Development Login Accounts

After running `seed_dev_data.py`, development-only test accounts are printed in your terminal (never use these default passwords in production):

| Role | Email | Dashboard Route |
| :--- | :--- | :--- |
| Platform Admin | `platform.admin@ps07.edu.in` | `/dashboard/platform-admin` |
| School Admin (School 1) | `school.admin@ghss-chennai.edu.in` | `/dashboard/school-admin` |
| Teacher (School 1) | `teacher@ghss-chennai.edu.in` | `/dashboard/teacher` |
| HOD (School 1) | `hod@ghss-chennai.edu.in` | `/dashboard/hod` |
| School Admin (School 2) | `school.admin@stxaviers-madurai.edu.in` | `/dashboard/school-admin` |

---

## 6. Running Automated Backend Tests

In `PS07_Question_Paper_Digitisation\backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```


---

## 7. Day 2 – OCR Integration & Question Paper Extraction

### What Was Added
1. **Automatic Digital vs. Scanned PDF Detection (`backend/app/services/ocr_service.py`):**
   - Uses **PyMuPDF (`fitz`)** to inspect every page of an uploaded PDF.
   - Pages with selectable text (`>= 40` non-whitespace characters) are extracted directly with **PyMuPDF** preserving exact reading order.
   - Scanned PDF pages (little/no selectable text) and **JPG/PNG images** are rendered to high-resolution PNGs and read using **PaddleOCR** (`paddleocr` when installed on Python 3.10–3.12, or **`rapidocr-onnxruntime`** running the official **PaddleOCR PP-OCR ONNX models** on Python 3.14!).
2. **Mathematical Expression Extraction (`backend/app/services/math_extractor.py`):**
   - Integrates **Pix2Text** automatically whenever `pix2text` is installed in the Python environment (Python 3.10–3.12 recommended).
   - Preserves real inline/Unicode mathematical expressions (`²`, `√`, `∫`, `=`, trig/calculus notation) without fabricating LaTeX when `pix2text` is not installed.
3. **Structured Question Parsing (`backend/app/services/question_parser.py`):**
   - Detects question numbers (`1.`, `Q1.`, `Question 5:`), section headers (`PART - I`, `SECTION - A`), MCQ options (`(a)`–`(d)`), subquestions (`(i)`, `(ii)`), marks (`[2 Marks]`, `(5)`), and `OR` alternatives.
   - Preserves exact question order (`order_index`) and original 1-based page numbers (`page_number`).
4. **Role & Question Bank Safety:**
   - **Only Teachers** can upload question papers (`POST /api/papers/upload`).
   - Uploaded papers move through `Uploaded` → `Processing` → `In review`.
   - Newly extracted questions are stored strictly as `Pending Review` and **never** enter the Approved Question Bank until approved by the HOD.
5. **Extraction Results Page (`/teacher/extractions` & `/teacher/extractions/:paperId`):**
   - Displays OCR engine metadata, document type (`digital` / `scanned` / `mixed` / `image`), page count, extraction errors (with Retry button), collapsible Raw OCR Text, and formatted question cards.

### Day 2 Python Packages (Simple English Explanation)
```powershell
# pymupdf: Reads digital PDF text and converts scanned PDF pages into images
# pillow: Opens, validates, and converts JPG/PNG images
# rapidocr-onnxruntime: Runs PaddleOCR's PP-OCR models using ONNX Runtime on Python 3.14
.\.venv\Scripts\python.exe -m pip install pymupdf pillow rapidocr-onnxruntime
```

> **Note on native `paddlepaddle` & `pix2text`:** On Python 3.14 (Windows), `paddlepaddle` does not yet publish prebuilt pip wheels. If you later create a **Python 3.11 or 3.12** virtual environment, you can install the native packages directly:
> ```powershell
> pip install paddlepaddle paddleocr pix2text
> ```
> The backend automatically detects and switches to native `PaddleOCR` and `Pix2Text` when they are installed.


---

## 8. Day 4 – Create New Question Paper, Marks Validation & PDF/DOCX Export

### Added Features
- **Teacher Sidebar Menu:** Added **Create New Question Paper** (`/teacher/create-paper`), clearly separated from **Upload Question Paper** (`/teacher/upload`).
- **Blueprint Configuration:** Add/remove sections (`MCQ`, `Very Short Answer`, `Short Answer`, `Long Answer`), question counts, marks per question, internal OR choices, duplicate control, and live total calculation.
- **Approved Question Selection:** Connected strictly to HOD-approved questions in the Question Bank with keyword search and filters (Class, Subject, Chapter, Topic, Marks, Question Type, Difficulty).
- **Strict Marks Validation (`backend/app/services/paper_generator.py`):**
  - Verifies every section count & total marks match the blueprint and overall Maximum Marks.
  - Internal `OR` alternatives are counted **once** and never double-counted.
  - Blocks PDF and DOCX export until validation passes (`400 Bad Request` on backend + disabled buttons on frontend).
- **Real File Export (`backend/app/services/paper_exporter.py`):**
  - **PDF Export:** Generated via **ReportLab**.
  - **DOCX Export:** Generated via **python-docx**.
  - Both include school name, board, examination heading, class, subject, academic year, duration, max marks, instructions, section headings, sequential question numbers, marks, MCQ options, subquestions, and OR alternatives.

### Install Day 4 Packages
```powershell
# reportlab: Generates formatted A4 PDF examination papers
# python-docx: Generates formatted A4 Microsoft Word (.docx) examination papers
.\.venv\Scripts\python.exe -m pip install reportlab python-docx
```

---

## 9. System Administrator, Profile Management, Syllabus, Blueprints & AI Generation Update

### New Role & Dashboards
- **System Administrator (Website Owner):** Separate role strictly isolated from `Platform Admin` (`403 Forbidden` if `Platform Admin` calls `/api/sysadmin/*`).
  - Account (dev seed): `sysadmin@ps07.edu.in` / `DevPass@2026` → `/sysadmin`
  - Features: System overview, API/DB health, Issue Management (with PNG/JPG screenshot viewer, priority, status, resolution notes & notifications), Feedback Management, Platform Updates/Announcements, and System Monitoring (backend error log table).
- **Platform Admin Support Menu:** Added `Report an Issue`, `Send Feedback`, and `System Updates` (with notification tracking).

### Editable Profile Settings (All 5 Roles)
- Edit Full Name & Phone Number (`PUT /api/auth/me`).
- Change Password requiring current password verification (`POST /api/auth/change-password`).
- Verified Email Change workflow (`POST /api/auth/request-email-change`, `POST /api/auth/verify-email-change`).
  - Set `EMAIL_VERIFY_DEV_ECHO=false` in production and wire SMTP delivery.

### Teacher Syllabus Management & Reusable Blueprints
- **Syllabus Management (`/teacher/syllabus`):** Upload PDF, DOCX, JPG, or PNG syllabuses; auto-extract text/units/chapters/topics; edit manually; replace file; download original; delete own syllabus.
- **Reusable Blueprints (`/teacher/blueprints`):** Create, edit, save, delete, and reuse blueprints with section distribution, unit-wise & chapter-wise weightage, difficulty distribution (Easy/Medium/Difficult = 100%), internal OR (counted once), and enforced **maximum 100 marks**.

### Three Question Paper Generation Methods (`/teacher/create-paper`)
1. **Option 1: Existing HOD-Approved Question Bank** (original Day 4 flow preserved).
2. **Option 2: Uploaded Syllabus (AI)** (`POST /api/generated-papers/generate-ai`): Uses backend LLM integration via `GEMINI_API_KEY` or `OPENAI_API_KEY` in `backend/.env`. Never fabricates questions; returns `503` if no AI key is configured.
3. **Option 3: Manual Creation** (`generation_mode: "manual"`): Create sections and questions from scratch with full blueprint validation and PDF/DOCX export.

### Optional AI Environment Variables (`backend/.env`)
```env
AI_PROVIDER=auto            # auto | gemini | openai
GEMINI_API_KEY=             # Google Gemini API key (keep server-side only!)
GEMINI_MODEL=gemini-2.0-flash
OPENAI_API_KEY=             # OpenAI or OpenAI-compatible API key
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
```
