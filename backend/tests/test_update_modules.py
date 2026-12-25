import asyncio
import io
import json
from unittest.mock import patch

import httpx
import pymupdf as fitz
import pytest
from docx import Document

from app.database import SessionLocal
from app.main import app
from app.models import (
    ActivityLog,
    Blueprint,
    BlueprintSection,
    ExtractedQuestion,
    GeneratedCustomQuestion,
    GeneratedPaperItem,
    GeneratedPaperSection,
    GeneratedQuestionPaper,
    PaperGenerationHistory,
    QuestionDuplicateReview,
    QuestionPaper,
    School,
    SchoolSharingPolicy,
    Syllabus,
    SyllabusChapter,
    SyllabusUnit,
    SystemAnnouncement,
    SystemErrorLog,
    SystemFeedback,
    SystemIssue,
    SystemNotification,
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


def make_png_bytes() -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    img = Image.new("RGB", (80, 60), color=(240, 245, 255))
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_syllabus_docx() -> bytes:
    doc = Document()
    doc.add_paragraph("UNIT 1: Algebra")
    doc.add_paragraph("Chapter 1: Quadratic Equations")
    doc.add_paragraph("- Standard form and roots")
    doc.add_paragraph("- Discriminant and nature of roots")
    doc.add_paragraph("Chapter 2: Matrices")
    doc.add_paragraph("- Matrix addition and multiplication")
    doc.add_paragraph("UNIT 2: Trigonometry")
    doc.add_paragraph("Chapter 3: Trigonometric Identities")
    doc.add_paragraph("- Basic identities and proofs")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.fixture(scope="module", autouse=True)
def seed_update_db():
    db = SessionLocal()
    try:
        for mdl in [
            PaperGenerationHistory,
            GeneratedCustomQuestion,
            GeneratedPaperItem,
            GeneratedPaperSection,
            GeneratedQuestionPaper,
            BlueprintSection,
            Blueprint,
            SyllabusChapter,
            SyllabusUnit,
            Syllabus,
            SystemNotification,
            SystemAnnouncement,
            SystemFeedback,
            SystemIssue,
            SystemErrorLog,
            ActivityLog,
            QuestionDuplicateReview,
            ExtractedQuestion,
            QuestionPaper,
            User,
            SchoolSharingPolicy,
            School,
        ]:
            db.query(mdl).delete()
        db.commit()

        s1 = School(school_name="GHSS Test Chennai")
        db.add(s1)
        db.flush()
        db.add(SchoolSharingPolicy(school_id=s1.id, sharing_enabled=False))

        db.add_all(
            [
                User(
                    name="Sys Owner",
                    email="sys@upd.edu",
                    password_hash=hash_password("Secret@123"),
                    role="System Administrator",
                    school_id=None,
                ),
                User(
                    name="Platform Admin U",
                    email="pa@upd.edu",
                    password_hash=hash_password("Secret@123"),
                    role="Platform Admin",
                    school_id=None,
                ),
                User(
                    name="Teacher U",
                    email="t@upd.edu",
                    password_hash=hash_password("Secret@123"),
                    role="Teacher",
                    school_id=s1.id,
                ),
            ]
        )
        db.commit()
        yield {"s1_id": s1.id}
    finally:
        db.close()


def login(email: str, password: str = "Secret@123") -> dict[str, str]:
    res = request("POST", "/api/auth/login", json={"identifier": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_workflow_a_sysadmin_isolation_issues_feedback_announcements():
    sys_h = login("sys@upd.edu")
    pa_h = login("pa@upd.edu")
    t_h = login("t@upd.edu")

    # Platform Admin & Teacher MUST be blocked from System Administrator dashboard
    assert request("GET", "/api/sysadmin/overview", headers=pa_h).status_code == 403
    assert request("GET", "/api/sysadmin/errors", headers=pa_h).status_code == 403
    assert request("GET", "/api/sysadmin/overview", headers=t_h).status_code == 403

    # Platform Admin cannot create System Administrator accounts
    bad_user = request(
        "POST",
        "/api/users",
        json={
            "name": "Fake Sys",
            "email": "fake@upd.edu",
            "password": "Password123",
            "role": "System Administrator",
        },
        headers=pa_h,
    )
    assert bad_user.status_code == 403

    # Platform Admin reports an issue with a valid PNG screenshot
    issue_res = request(
        "POST",
        "/api/issues",
        data={
            "title": "OCR timeout on large scan",
            "description": "Large scanned PDFs take longer than expected.",
            "category": "OCR / Extraction",
            "priority": "High",
        },
        files={"screenshot": ("err.png", io.BytesIO(make_png_bytes()), "image/png")},
        headers=pa_h,
    )
    assert issue_res.status_code == 201, issue_res.text
    issue_id = issue_res.json()["id"]
    assert issue_res.json()["has_screenshot"] is True

    # SysAdmin views overview, screenshot, and resolves issue -> Platform Admin notified
    ov = request("GET", "/api/sysadmin/overview", headers=sys_h)
    assert ov.status_code == 200
    assert ov.json()["total_issues"] == 1

    shot = request("GET", f"/api/issues/{issue_id}/screenshot", headers=sys_h)
    assert shot.status_code == 200
    assert shot.content.startswith(b"\x89PNG")

    upd = request(
        "PUT",
        f"/api/issues/{issue_id}",
        json={"status": "Resolved", "admin_response": "Added batch timeout safeguard."},
        headers=sys_h,
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "Resolved"

    # Platform Admin receives resolution notification
    notifs = request("GET", "/api/notifications", headers=pa_h)
    assert notifs.status_code == 200
    assert any("Issue Resolved" in n["title"] for n in notifs.json())

    # Feedback & Announcement flow
    fb = request(
        "POST",
        "/api/feedback",
        json={"subject": "Add dark mode", "message": "Would love a dark theme option.", "category": "Suggestion"},
        headers=pa_h,
    )
    assert fb.status_code == 201
    fb_reply = request(
        "PUT",
        f"/api/feedback/{fb.json()['id']}",
        json={"status": "Planned", "admin_reply": "Scheduled for next release."},
        headers=sys_h,
    )
    assert fb_reply.status_code == 200

    ann = request(
        "POST",
        "/api/announcements",
        json={"title": "Maintenance Window", "message": "System restarts Sunday 2 AM.", "announcement_type": "Maintenance"},
        headers=sys_h,
    )
    assert ann.status_code == 201
    pa_notifs = request("GET", "/api/notifications", headers=pa_h).json()
    assert any("Maintenance Window" in n["title"] for n in pa_notifs)


def test_workflow_b_profile_edit_password_and_email_verification():
    t_h = login("t@upd.edu")

    # Update name & phone
    upd = request(
        "PUT",
        "/api/auth/me",
        json={"name": "Teacher Updated Name", "phone_number": "+91 98765 43210"},
        headers=t_h,
    )
    assert upd.status_code == 200
    assert upd.json()["name"] == "Teacher Updated Name"
    assert upd.json()["phone_number"] == "+91 98765 43210"
    assert upd.json()["role"] == "Teacher"

    # Logout / re-login confirms persistence
    t_h2 = login("t@upd.edu")
    me = request("GET", "/api/auth/me", headers=t_h2)
    assert me.json()["name"] == "Teacher Updated Name"

    # Wrong current password rejected
    bad_pwd = request(
        "POST",
        "/api/auth/change-password",
        json={"current_password": "WrongPassword", "new_password": "NewPassword@1"},
        headers=t_h2,
    )
    assert bad_pwd.status_code == 400

    # Valid password change works & persists
    ok_pwd = request(
        "POST",
        "/api/auth/change-password",
        json={"current_password": "Secret@123", "new_password": "NewPassword@1"},
        headers=t_h2,
    )
    assert ok_pwd.status_code == 200
    t_h3 = login("t@upd.edu", "NewPassword@1")

    # Email change with verification token
    req_email = request(
        "POST",
        "/api/auth/request-email-change",
        json={"new_email": "teacher.new@upd.edu", "current_password": "NewPassword@1"},
        headers=t_h3,
    )
    assert req_email.status_code == 200
    token = req_email.json()["verification_token_dev"]
    ver = request("POST", "/api/auth/verify-email-change", json={"token": token}, headers=t_h3)
    assert ver.status_code == 200
    assert ver.json()["email"] == "teacher.new@upd.edu"

    # Revert back for downstream tests
    assert request("POST", "/api/auth/change-password", json={"current_password": "NewPassword@1", "new_password": "Secret@123"}, headers=login("teacher.new@upd.edu", "NewPassword@1")).status_code == 200


def test_workflow_c_syllabus_blueprint_ai_and_honest_503():
    t_h = login("teacher.new@upd.edu")

    # 1. Upload DOCX syllabus and verify extracted units/chapters
    up = request(
        "POST",
        "/api/syllabuses/upload",
        data={
            "class_name": "Class 10",
            "subject": "Mathematics",
            "academic_year": "2025-2026",
            "title": "Class 10 Maths Term Syllabus",
        },
        files={
            "file": (
                "maths_syllabus.docx",
                io.BytesIO(make_syllabus_docx()),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        headers=t_h,
    )
    assert up.status_code == 201, up.text
    syl_id = up.json()["id"]
    assert up.json()["unit_count"] == 2
    assert up.json()["chapter_count"] == 3

    # 2. Blueprint accepts flexible custom marks (e.g. 150 marks, NO fixed 100-mark cap!)
    #    and flags mismatch mathematically when section total != max_marks.
    bp150 = request(
        "POST",
        "/api/blueprints",
        json={
            "name": "Comprehensive 150M Blueprint",
            "class_name": "Class 10",
            "subject": "Mathematics",
            "academic_year": "2025-2026",
            "exam_name": "Comprehensive Exam",
            "max_marks": 150,
            "duration": "3.5 Hours",
            "sections": [
                {"section_name": "PART - I", "question_type": "Long Answer", "num_questions": 15, "marks_per_question": 10, "allow_internal_or": True},
            ],
            "difficulty_distribution": {"Easy": 20, "Medium": 50, "Difficult": 30},
        },
        headers=t_h,
    )
    assert bp150.status_code == 201, bp150.text
    assert bp150.json()["max_marks"] == 150
    assert bp150.json()["validation"]["valid"] is True

    # Invalid zero/negative max_marks rejected (422)
    zero_bp = request(
        "POST",
        "/api/blueprints",
        json={
            "name": "Zero BP",
            "class_name": "Class 10",
            "subject": "Mathematics",
            "academic_year": "2025-2026",
            "exam_name": "Invalid",
            "max_marks": 0,
            "sections": [{"section_name": "PART - I", "question_type": "MCQ", "num_questions": 1, "marks_per_question": 1}],
        },
        headers=t_h,
    )
    assert zero_bp.status_code == 422

    # 150-mark manual paper generates valid PDF and DOCX displaying "Maximum Marks: 150"
    m150 = request(
        "POST",
        "/api/generated-papers",
        json={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Mathematics",
            "exam_name": "150M Test",
            "academic_year": "2025-2026",
            "duration": "3.5 Hours",
            "max_marks": 150,
            "generation_mode": "manual",
            "blueprint_id": bp150.json()["id"],
            "sections": [
                {
                    "section_name": "PART - I",
                    "question_type": "Long Answer",
                    "num_questions": 15,
                    "marks_per_question": 10,
                    "allow_internal_or": True,
                    "custom_questions": [
                        {"question_text": f"Long Mathematics question {i}.", "marks": 10, "difficulty": "Medium"}
                        for i in range(1, 16)
                    ],
                }
            ],
        },
        headers=t_h,
    )
    assert m150.status_code == 201, m150.text
    assert m150.json()["marks_valid"] is True
    assert m150.json()["max_marks"] == 150
    pdf150 = request("GET", f"/api/generated-papers/{m150.json()['id']}/export/pdf", headers=t_h)
    assert pdf150.status_code == 200
    d150 = fitz.open(stream=pdf150.content, filetype="pdf")
    txt150 = "\n".join(p.get_text("text") for p in d150)
    d150.close()
    assert "150" in txt150
    docx150 = request("GET", f"/api/generated-papers/{m150.json()['id']}/export/docx", headers=t_h)
    assert docx150.status_code == 200

    # 3. Valid reusable blueprint (100 marks, OR counted once)
    bp_res = request(
        "POST",
        "/api/blueprints",
        json={
            "name": "Standard 100M Blueprint",
            "class_name": "Class 10",
            "subject": "Mathematics",
            "academic_year": "2025-2026",
            "exam_name": "Model Exam",
            "max_marks": 100,
            "duration": "3 Hours",
            "syllabus_id": syl_id,
            "sections": [
                {"section_name": "PART - I", "question_type": "MCQ", "num_questions": 10, "marks_per_question": 2, "allow_internal_or": False},
                {"section_name": "PART - II", "question_type": "Long Answer", "num_questions": 8, "marks_per_question": 10, "allow_internal_or": True},
            ],
            "unit_weightage": [
                {"unit_number": "1", "unit_name": "Algebra", "marks": 60},
                {"unit_number": "2", "unit_name": "Trigonometry", "marks": 40},
            ],
            "difficulty_distribution": {"Easy": 30, "Medium": 50, "Difficult": 20},
        },
        headers=t_h,
    )
    assert bp_res.status_code == 201, bp_res.text
    bp_id = bp_res.json()["id"]
    assert bp_res.json()["validation"]["valid"] is True

    # 4. Honest 503 when NO AI key is configured
    with patch(
        "app.routes.generated_papers.get_ai_provider_status",
        return_value={"configured": False, "active_provider": None, "message": "No AI key configured."},
    ):
        no_key = request(
            "POST",
            "/api/generated-papers/generate-ai",
            json={
                "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
                "class_name": "Class 10",
                "medium": "English",
                "subject": "Mathematics",
                "exam_name": "Model Exam",
                "academic_year": "2025-2026",
                "duration": "1 Hour",
                "max_marks": 10,
                "syllabus_id": syl_id,
                "sections": [{"section_name": "PART - I", "question_type": "Short Answer", "num_questions": 2, "marks_per_question": 5, "allow_internal_or": True}],
            },
            headers=t_h,
        )
        assert no_key.status_code == 503

    # 3b. Filter blueprints by class & subject and verify reusable 50-mark blueprint (no 10-mark cap!)
    bp_list = request("GET", "/api/blueprints?class_name=Class+10&subject=Mathematics", headers=t_h)
    assert bp_list.status_code == 200
    assert any(b["id"] == bp_id for b in bp_list.json())

    bp75_res = request(
        "POST",
        "/api/blueprints",
        json={
            "name": "Reusable 50M Unit Test Blueprint",
            "class_name": "Class 10",
            "subject": "Mathematics",
            "academic_year": "2025-2026",
            "exam_name": "Unit Test",
            "max_marks": 50,
            "duration": "2 Hours",
            "syllabus_id": syl_id,
            "sections": [
                {"section_name": "PART - I", "question_type": "Short Answer", "num_questions": 2, "marks_per_question": 25, "allow_internal_or": True},
            ],
            "difficulty_distribution": {"Easy": 30, "Medium": 50, "Difficult": 20},
        },
        headers=t_h,
    )
    assert bp75_res.status_code == 201, bp75_res.text
    bp50_id = bp75_res.json()["id"]
    bp_count_before = len(request("GET", "/api/blueprints", headers=t_h).json())

    # 5. Mocked AI provider -> saved blueprint (50M) controls master structure; NO duplicate blueprint created
    mock_ai_sections = [
        {
            "section_index": 1,
            "questions": [
                {
                    "question_text": "Define the discriminant of a quadratic equation.",
                    "options": [],
                    "or_alternative_text": "Solve x^2 - 4x + 4 = 0.",
                    "difficulty": "Easy",
                    "unit_name": "Algebra",
                    "chapter_name": "Quadratic Equations",
                    "topic_name": "Discriminant",
                },
                {
                    "question_text": "Prove sin^2(theta) + cos^2(theta) = 1.",
                    "options": [],
                    "or_alternative_text": "Explain matrix addition rules.",
                    "difficulty": "Medium",
                    "unit_name": "Trigonometry",
                    "chapter_name": "Trigonometric Identities",
                    "topic_name": "Basic identities",
                },
            ],
        }
    ]
    with (
        patch(
            "app.routes.generated_papers.get_ai_provider_status",
            return_value={"configured": True, "active_provider": "gemini", "model": "mock-gemini", "message": "ok"},
        ),
        patch(
            "app.routes.generated_papers.generate_paper_questions_ai",
            return_value=(mock_ai_sections, "gemini:mock-gemini"),
        ),
    ):
        ai_res = request(
            "POST",
            "/api/generated-papers/generate-ai",
            json={
                "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
                "class_name": "Class 10",
                "medium": "English",
                "subject": "Mathematics",
                "exam_name": "AI Syllabus Practice Paper",
                "academic_year": "2025-2026",
                "duration": "1 Hour",
                "max_marks": 10,  # Client sends 10, but saved blueprint (50M) MUST win!
                "syllabus_id": syl_id,
                "blueprint_id": bp50_id,
                "sections": [{"section_name": "PART - I", "question_type": "Short Answer", "num_questions": 2, "marks_per_question": 5, "allow_internal_or": True}],
            },
            headers=t_h,
        )
    assert ai_res.status_code == 201, ai_res.text
    gp = ai_res.json()
    gp_id = gp["id"]
    assert gp["max_marks"] == 50  # Master blueprint enforced!
    assert gp["duration"] == "2 Hours"
    assert gp["marks_valid"] is True
    assert gp["calculated_total_marks"] == 50  # OR counted once!
    # Verify NO duplicate blueprint record was created during generation
    bp_count_after = len(request("GET", "/api/blueprints", headers=t_h).json())
    assert bp_count_after == bp_count_before

    # Edit question text
    cq_id = gp["sections"][0]["custom_questions"][0]["id"]
    edit_res = request(
        "PUT",
        f"/api/generated-papers/{gp_id}/custom-questions/{cq_id}",
        json={"question_text": "Edited: State the discriminant formula and its meaning."},
        headers=t_h,
    )
    assert edit_res.status_code == 200

    # Finalize (saves validated Draft without granting HOD Approved status) & Export PDF
    fin = request("POST", f"/api/generated-papers/{gp_id}/finalize", headers=t_h)
    assert fin.status_code == 200
    assert fin.json()["paper_status"] == "Draft"

    pdf = request("GET", f"/api/generated-papers/{gp_id}/export/pdf", headers=t_h)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-")
    doc = fitz.open(stream=pdf.content, filetype="pdf")
    txt = "\n".join(p.get_text("text") for p in doc)
    doc.close()
    assert "Edited: State the discriminant formula" in txt
    assert "(OR)" in txt


def test_workflow_e_manual_paper_creation_validation_and_pdf():
    t_h = login("teacher.new@upd.edu")

    # Mismatched manual paper blocks PDF export
    bad = request(
        "POST",
        "/api/generated-papers",
        json={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Science",
            "exam_name": "Manual Test",
            "academic_year": "2025-2026",
            "duration": "1 Hour",
            "max_marks": 10,
            "generation_mode": "manual",
            "sections": [
                {
                    "section_name": "PART - I",
                    "question_type": "Short Answer",
                    "num_questions": 2,
                    "marks_per_question": 5,
                    "allow_internal_or": True,
                    "custom_questions": [
                        {"question_text": "State Newton's first law.", "marks": 5, "difficulty": "Easy"}
                    ],
                }
            ],
        },
        headers=t_h,
    )
    assert bad.status_code == 201
    bad_id = bad.json()["id"]
    assert bad.json()["marks_valid"] is False
    assert request("GET", f"/api/generated-papers/{bad_id}/export/pdf", headers=t_h).status_code == 400

    # Add second question with OR choice -> becomes valid (10 marks, NOT 15)
    add_q = request(
        "POST",
        f"/api/generated-papers/{bad_id}/custom-questions",
        json={
            "question_text": "State Ohm's law with formula.",
            "or_alternative_text": "Define resistance and its SI unit.",
            "marks": 5,
            "difficulty": "Medium",
        },
        headers=t_h,
    )
    assert add_q.status_code == 201
    assert add_q.json()["marks_valid"] is True
    assert add_q.json()["calculated_total_marks"] == 10

    pdf = request("GET", f"/api/generated-papers/{bad_id}/export/pdf", headers=t_h)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-")

    hist = request("GET", f"/api/generated-papers/{bad_id}/history", headers=t_h)
    assert hist.status_code == 200
    assert len(hist.json()) >= 1


def test_syllabus_configurable_upload_size_limit():
    sys_h = login("sys@upd.edu")
    pa_h = login("pa@upd.edu")
    t_h = login("teacher.new@upd.edu")

    # Default limit must be 50 MB (no longer hardcoded 20 MB)
    cfg = request("GET", "/api/syllabuses/config", headers=t_h)
    assert cfg.status_code == 200
    assert cfg.json()["max_upload_size_mb"] == 50

    # Non-System Administrators MUST be blocked (403) from changing upload limits
    assert request("PUT", "/api/sysadmin/settings", json={"syllabus_max_upload_mb": 100}, headers=pa_h).status_code == 403
    assert request("PUT", "/api/sysadmin/settings", json={"syllabus_max_upload_mb": 100}, headers=t_h).status_code == 403

    # System Admin lowers limit to 1 MB -> 1.5 MB PDF is rejected with 413 mentioning "1 MB"
    upd1 = request("PUT", "/api/sysadmin/settings", json={"syllabus_max_upload_mb": 1}, headers=sys_h)
    assert upd1.status_code == 200
    assert upd1.json()["syllabus_max_upload_mb"] == 1

    oversized_pdf = b"%PDF-1.4\n" + (b"0" * (1600 * 1024))
    rej = request(
        "POST",
        "/api/syllabuses/upload",
        data={"class_name": "Class 10", "subject": "Science", "academic_year": "2025-2026"},
        files={"file": ("big.pdf", io.BytesIO(oversized_pdf), "application/pdf")},
        headers=t_h,
    )
    assert rej.status_code == 413
    assert "1 MB" in rej.json()["detail"]

    # System Admin increases limit to 75 MB -> config updates immediately
    upd75 = request("PUT", "/api/sysadmin/settings", json={"syllabus_max_upload_mb": 75}, headers=sys_h)
    assert upd75.status_code == 200
    assert request("GET", "/api/syllabuses/config", headers=t_h).json()["max_upload_size_mb"] == 75

    # Restore default 50 MB
    assert request("PUT", "/api/sysadmin/settings", json={"syllabus_max_upload_mb": 50}, headers=sys_h).status_code == 200
