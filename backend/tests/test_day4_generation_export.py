import asyncio
import io
import httpx
import pytest
import pymupdf as fitz
from docx import Document

from app.database import SessionLocal
from app.main import app
from app.models import (
    ActivityLog,
    ExtractedQuestion,
    GeneratedPaperItem,
    GeneratedPaperSection,
    GeneratedQuestionPaper,
    QuestionDuplicateReview,
    QuestionPaper,
    School,
    SchoolSharingPolicy,
    User,
)
from app.services.auth_service import hash_password


def request(method: str, url: str, **kwargs) -> httpx.Response:
    async def _send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as async_client:
            return await async_client.request(method, url, **kwargs)

    return asyncio.run(_send())


def build_source_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    lines = [
        "TAMIL NADU STATE BOARD (SAMACHEER KALVI) - CLASS 10 MATHEMATICS",
        "PART - I (1 Mark)",
        "1. What is the value of sin(30)?",
        "(a) 1/2 (b) 1/3 (c) 1 (d) 0",
        "2. If x < 5 and x is a prime number, what is the largest value of x?",
        "(a) 2 (b) 3 (c) 4 (d) 5",
        "PART - II (2 Marks)",
        "3. Solve x^2 - 5x + 6 = 0. [2 Marks]",
        "4. Find the HCF of 12 and 18. [2 Marks]",
        "PART - III (4 Marks)",
        "5. Prove the Pythagoras theorem with a neat diagram. [4 Marks]",
        "6. Derive the quadratic formula for ax^2 + bx + c = 0. [4 Marks]",
    ]
    y = 55
    for line in lines:
        page.insert_text((50, y), line, fontsize=11)
        y += 28
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture(scope="module", autouse=True)
def seed_day4_db():
    db = SessionLocal()
    try:
        db.query(GeneratedPaperItem).delete()
        db.query(GeneratedPaperSection).delete()
        db.query(GeneratedQuestionPaper).delete()
        db.query(ActivityLog).delete()
        db.query(QuestionDuplicateReview).delete()
        db.query(ExtractedQuestion).delete()
        db.query(QuestionPaper).delete()
        db.query(User).delete()
        db.query(SchoolSharingPolicy).delete()
        db.query(School).delete()
        db.commit()

        s1 = School(school_name="Government Higher Secondary School, Chennai")
        s2 = School(school_name="St. Xavier's Matriculation School, Madurai")
        db.add_all([s1, s2])
        db.flush()
        db.add_all(
            [
                SchoolSharingPolicy(school_id=s1.id, sharing_enabled=False),
                SchoolSharingPolicy(school_id=s2.id, sharing_enabled=False),
            ]
        )

        db.add_all(
            [
                User(
                    name="Day4 Teacher 1",
                    email="t1@day4.edu",
                    password_hash=hash_password("Secret@123"),
                    role="Teacher",
                    school_id=s1.id,
                ),
                User(
                    name="Day4 HOD 1",
                    email="h1@day4.edu",
                    password_hash=hash_password("Secret@123"),
                    role="HOD",
                    school_id=s1.id,
                ),
                User(
                    name="Day4 Teacher 2",
                    email="t2@day4.edu",
                    password_hash=hash_password("Secret@123"),
                    role="Teacher",
                    school_id=s2.id,
                ),
            ]
        )
        db.commit()
        yield {"s1_id": s1.id, "s2_id": s2.id}
    finally:
        db.close()


def login_headers(email: str) -> dict[str, str]:
    res = request(
        "POST",
        "/api/auth/login",
        json={"identifier": email, "password": "Secret@123"},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_full_day4_generation_marks_validation_and_real_exports(seed_day4_db):
    s1_id = str(seed_day4_db["s1_id"])
    t1 = login_headers("t1@day4.edu")
    h1 = login_headers("h1@day4.edu")
    t2 = login_headers("t2@day4.edu")

    # 1. Teacher uploads real sample PDF and runs OCR extraction
    up = request(
        "POST",
        "/api/papers/upload",
        data={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Mathematics",
            "academic_year": "2025-2026",
            "examination_type": "Quarterly",
            "school_id": s1_id,
            "auto_extract": "false",
        },
        files={"file": ("class10_maths_src.pdf", io.BytesIO(build_source_pdf()), "application/pdf")},
        headers=t1,
    )
    assert up.status_code == 201
    src_paper_id = up.json()["id"]

    ext = request("POST", f"/api/papers/{src_paper_id}/extract", headers=t1)
    assert ext.status_code == 200
    qs = ext.json()["questions"]
    assert len(qs) == 6

    # 2. Cannot create a generated paper using unapproved (Pending Review) questions
    blocked = request(
        "POST",
        "/api/generated-papers",
        json={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Mathematics",
            "exam_name": "Test Exam",
            "academic_year": "2025-2026",
            "duration": "2 Hours",
            "max_marks": 10,
            "sections": [
                {
                    "section_name": "PART - I",
                    "question_type": "MCQ",
                    "num_questions": 1,
                    "marks_per_question": 10,
                    "items": [{"question_id": qs[0]["id"]}],
                }
            ],
        },
        headers=t1,
    )
    assert blocked.status_code == 400
    assert "not hod-approved" in blocked.json()["detail"].lower()

    # 3. Teacher cannot approve own question (403)
    assert request("POST", f"/api/questions/{qs[0]['id']}/approve", json={}, headers=t1).status_code == 403

    # 4. Digitised OCR questions are blocked from HOD submit (400) and verified by Teacher directly
    assert request("POST", f"/api/papers/{src_paper_id}/questions/submit", headers=t1).status_code == 400
    for q in qs:
        vr = request(
            "POST",
            f"/api/questions/{q['id']}/teacher-verify",
            json={"decision": "Approved", "note": "Verified against page image."},
            headers=t1,
        )
        assert vr.status_code == 200

    # 5. Mismatched marks paper saves with marks_valid=False and BLOCKS PDF & DOCX exports
    mismatch = request(
        "POST",
        "/api/generated-papers",
        json={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Mathematics",
            "exam_name": "Quarterly Examination",
            "academic_year": "2025-2026",
            "duration": "3 Hours",
            "max_marks": 25,
            "sections": [
                {
                    "section_name": "PART - I",
                    "question_type": "MCQ",
                    "num_questions": 2,
                    "marks_per_question": 1,
                    "items": [{"question_id": qs[0]["id"]}, {"question_id": qs[1]["id"]}],
                }
            ],
        },
        headers=t1,
    )
    assert mismatch.status_code == 201
    bad_id = mismatch.json()["id"]
    assert mismatch.json()["marks_valid"] is False
    assert request("GET", f"/api/generated-papers/{bad_id}/export/pdf", headers=t1).status_code == 400
    assert request("GET", f"/api/generated-papers/{bad_id}/export/docx", headers=t1).status_code == 400

    # 6. Valid blueprint paper WITH internal OR alternative (counted ONCE = 10 marks, NOT 14!)
    valid_res = request(
        "POST",
        "/api/generated-papers",
        json={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Mathematics",
            "exam_name": "Quarterly Examination",
            "paper_heading": "QUARTERLY MODEL EXAMINATION",
            "school_name_heading": "Government Higher Secondary School, Chennai",
            "academic_year": "2025-2026",
            "exam_date": "2026-09-25",
            "duration": "1.5 Hours",
            "max_marks": 10,
            "instructions": "1. Answer all sections cleanly.\n2. Show all steps.",
            "sections": [
                {
                    "section_name": "PART - I",
                    "question_type": "MCQ",
                    "num_questions": 2,
                    "marks_per_question": 1,
                    "allow_internal_or": False,
                    "items": [
                        {"question_id": qs[0]["id"]},
                        {"question_id": qs[1]["id"]},
                    ],
                },
                {
                    "section_name": "PART - II",
                    "question_type": "Short Answer",
                    "num_questions": 2,
                    "marks_per_question": 2,
                    "allow_internal_or": False,
                    "items": [
                        {"question_id": qs[2]["id"]},
                        {"question_id": qs[3]["id"]},
                    ],
                },
                {
                    "section_name": "PART - III",
                    "question_type": "Long Answer",
                    "num_questions": 1,
                    "marks_per_question": 4,
                    "allow_internal_or": True,
                    "items": [
                        {"question_id": qs[4]["id"], "or_question_id": qs[5]["id"]},
                    ],
                },
            ],
        },
        headers=t1,
    )
    assert valid_res.status_code == 201, valid_res.text
    gp = valid_res.json()
    gp_id = gp["id"]
    assert gp["marks_valid"] is True
    assert gp["calculated_total_marks"] == 10  # OR alternative NOT double-counted!

    # Cross-school teacher blocked (403)
    assert request("GET", f"/api/generated-papers/{gp_id}", headers=t2).status_code == 403
    assert request("GET", f"/api/generated-papers/{gp_id}/export/pdf", headers=t2).status_code == 403

    # 7. Export REAL PDF and open with PyMuPDF to verify contents
    pdf_res = request("GET", f"/api/generated-papers/{gp_id}/export/pdf", headers=t1)
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF-")
    opened_pdf = fitz.open(stream=pdf_res.content, filetype="pdf")
    pdf_text = "\n".join(page.get_text("text") for page in opened_pdf)
    opened_pdf.close()
    assert "Government Higher Secondary School, Chennai" in pdf_text
    assert "QUARTERLY MODEL EXAMINATION" in pdf_text
    assert "PART - III" in pdf_text
    assert "(OR)" in pdf_text
    assert "Pythagoras theorem" in pdf_text
    assert "quadratic formula" in pdf_text

    # 8. Export REAL DOCX and open with python-docx to verify contents
    docx_res = request("GET", f"/api/generated-papers/{gp_id}/export/docx", headers=t1)
    assert docx_res.status_code == 200
    opened_docx = Document(io.BytesIO(docx_res.content))
    docx_text = "\n".join(p.text for p in opened_docx.paragraphs)
    assert "Government Higher Secondary School, Chennai" in docx_text
    assert "QUARTERLY MODEL EXAMINATION" in docx_text
    assert "(OR)" in docx_text
    assert "Pythagoras theorem" in docx_text
    assert "quadratic formula" in docx_text
