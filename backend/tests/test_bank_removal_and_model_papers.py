import asyncio
import io
from unittest.mock import patch

import httpx
import pymupdf as fitz
import pytest

from app.database import SessionLocal
from app.main import app
from app.models import (
    ActivityLog,
    ExtractedQuestion,
    GeneratedPaperItem,
    GeneratedPaperSection,
    GeneratedQuestionPaper,
    GroupSubject,
    ModelExaminationPaper,
    QuestionBankRemovalLog,
    QuestionPaper,
    School,
    SchoolGroup,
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


def make_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 72), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture(scope="module", autouse=True)
def seed_db():
    db = SessionLocal()
    try:
        for mdl in [
            QuestionBankRemovalLog,
            ModelExaminationPaper,
            GeneratedPaperItem,
            GeneratedPaperSection,
            GeneratedQuestionPaper,
            ExtractedQuestion,
            QuestionPaper,
            GroupSubject,
            SchoolGroup,
            ActivityLog,
            User,
            SchoolSharingPolicy,
            School,
        ]:
            db.query(mdl).delete()
        db.commit()

        sa = School(school_name="Gamma Higher Secondary")
        sb = School(school_name="Delta Matriculation")
        db.add_all([sa, sb])
        db.flush()
        db.add_all(
            [
                SchoolSharingPolicy(school_id=sa.id, sharing_enabled=False),
                SchoolSharingPolicy(school_id=sb.id, sharing_enabled=False),
            ]
        )
        ha = User(name="Gamma HOD", email="h@gamma.edu", password_hash=hash_password("Pass@123"), role="HOD", school_id=sa.id)
        ta = User(name="Gamma Teacher", email="t@gamma.edu", password_hash=hash_password("Pass@123"), role="Teacher", school_id=sa.id)
        adm_a = User(name="Gamma Admin", email="a@gamma.edu", password_hash=hash_password("Pass@123"), role="School Admin", school_id=sa.id)
        hb = User(name="Delta HOD", email="h@delta.edu", password_hash=hash_password("Pass@123"), role="HOD", school_id=sb.id)
        tb = User(name="Delta Teacher", email="t@delta.edu", password_hash=hash_password("Pass@123"), role="Teacher", school_id=sb.id)
        db.add_all([ha, ta, adm_a, hb, tb])
        db.commit()
        yield {"sa_id": sa.id, "sb_id": sb.id, "ta_id": ta.id, "ha_id": ha.id}
    finally:
        db.close()


def login(email: str) -> dict[str, str]:
    res = request("POST", "/api/auth/login", json={"identifier": email, "password": "Pass@123"})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_question_bank_soft_removal_audit_and_historical_preservation(seed_db):
    ha = login("h@gamma.edu")
    ta = login("t@gamma.edu")
    hb = login("h@delta.edu")

    db = SessionLocal()
    src = QuestionPaper(
        filename="src_bank.pdf",
        original_filename="src_bank.pdf",
        board_name="Tamil Nadu State Board (Samacheer Kalvi)",
        class_name="Class 10",
        medium="English",
        subject="Mathematics",
        academic_year="2025-2026",
        examination_type="Quarterly",
        school_id=seed_db["sa_id"],
        uploaded_by=seed_db["ta_id"],
        file_type="PDF",
        file_size=512,
        file_path="uploads/src_bank.pdf",
        status="In review",
    )
    db.add(src)
    db.flush()
    q1 = ExtractedQuestion(
        paper_id=src.id,
        school_id=seed_db["sa_id"],
        order_index=1,
        question_number="1",
        question_text="Solve x^2 - 5x + 6 = 0.",
        marks=5,
        question_type="Short Answer",
        status="Approved",
    )
    q2 = ExtractedQuestion(
        paper_id=src.id,
        school_id=seed_db["sa_id"],
        order_index=2,
        question_number="2",
        question_text="State Pythagoras theorem.",
        marks=5,
        question_type="Short Answer",
        status="Approved",
    )
    db.add_all([q1, q2])
    db.flush()

    # Existing generated paper already referencing q1
    gp = GeneratedQuestionPaper(
        school_id=seed_db["sa_id"],
        created_by=seed_db["ta_id"],
        board_name="Tamil Nadu State Board (Samacheer Kalvi)",
        class_name="Class 10",
        medium="English",
        subject="Mathematics",
        exam_name="Existing Exam",
        paper_heading="EXISTING EXAM",
        school_name_heading="Gamma Higher Secondary",
        academic_year="2025-2026",
        duration="1 Hour",
        max_marks=5,
        generation_mode="question_bank",
        paper_status="Approved",
        marks_valid=True,
        calculated_total_marks=5,
    )
    db.add(gp)
    db.flush()
    sec = GeneratedPaperSection(
        generated_paper_id=gp.id,
        section_order=1,
        section_name="PART - I",
        question_type="Short Answer",
        num_questions=1,
        marks_per_question=5,
        section_total_marks=5,
    )
    db.add(sec)
    db.flush()
    db.add(
        GeneratedPaperItem(
            generated_paper_id=gp.id,
            section_id=sec.id,
            question_id=q1.id,
            sequential_number=1,
            marks=5,
        )
    )
    db.commit()
    q1_id, q2_id, gp_id = q1.id, q2.id, gp.id
    db.close()

    # Unauthorized roles blocked (403)
    assert request("POST", f"/api/questions/{q1_id}/remove-from-bank", json={"reason": "bad"}, headers=ta).status_code == 403
    assert request("POST", f"/api/questions/{q1_id}/remove-from-bank", json={"reason": "bad"}, headers=hb).status_code == 403

    # Verify both active initially
    before = request("GET", "/api/questions/bank", headers=ha).json()
    assert {q["id"] for q in before} == {q1_id, q2_id}

    # HOD soft-removes q1 with reason
    rem = request(
        "POST",
        f"/api/questions/{q1_id}/remove-from-bank",
        json={"reason": "Superseded by revised edition question"},
        headers=ha,
    )
    assert rem.status_code == 200, rem.text

    # Re-removing returns 409
    assert request("POST", f"/api/questions/{q1_id}/remove-from-bank", json={"reason": "dup"}, headers=ha).status_code == 409

    # Disappears from active Question Bank immediately
    after = request("GET", "/api/questions/bank", headers=ha).json()
    assert [q["id"] for q in after] == [q2_id]

    # Audit history recorded cleanly
    hist = request("GET", "/api/questions/bank/removal-history", headers=ha).json()
    assert len(hist) == 1
    assert hist[0]["question_id"] == q1_id
    assert hist[0]["removed_by_name"] == "Gamma HOD"
    assert "Superseded" in hist[0]["reason"]
    assert hist[0]["paper_name"] == "src_bank.pdf"

    # Historical DB row preserved
    db = SessionLocal()
    preserved = db.query(ExtractedQuestion).filter(ExtractedQuestion.id == q1_id).first()
    assert preserved is not None
    assert preserved.removed_from_bank is True
    assert preserved.question_text == "Solve x^2 - 5x + 6 = 0."
    db.close()

    # Existing approved generated paper referencing q1 is COMPLETELY unaffected!
    gp_detail = request("GET", f"/api/generated-papers/{gp_id}", headers=ha)
    assert gp_detail.status_code == 200
    assert gp_detail.json()["paper_status"] == "Approved"
    assert gp_detail.json()["sections"][0]["items"][0]["question"]["id"] == q1_id
    assert gp_detail.json()["sections"][0]["items"][0]["question"]["question_text"] == "Solve x^2 - 5x + 6 = 0."


def test_model_examination_papers_full_crud_preview_and_permissions():
    ha = login("h@gamma.edu")
    ta = login("t@gamma.edu")
    adm_a = login("a@gamma.edu")
    hb = login("h@delta.edu")
    tb = login("t@delta.edu")

    # Configure Class 12 group
    grp = request(
        "POST",
        "/api/school-groups",
        json={
            "group_name": "CS-Maths",
            "group_code": "CSM",
            "subjects": [{"subject_name": "Computer Science", "subject_code": "CS"}],
        },
        headers=adm_a,
    )
    assert grp.status_code == 201
    gid = grp.json()["id"]
    cs_sid = grp.json()["subjects"][0]["id"]

    pdf_v1 = make_pdf(
        "Tamil Nadu State Board Samacheer Kalvi\n"
        "Class 10 Model Exam 2025-2026\n"
        "Subject: Science\n"
        "1. Explain refraction of light. [5 Marks]\n"
    )
    pdf_v2 = make_pdf("Updated Model Paper Version 2 — Science 75 Marks")

    # Auto-detect metadata works for HOD
    with patch("app.services.paper_detector.get_ai_provider_status", return_value={"configured": False}):
        det = request(
            "POST",
            "/api/model-papers/detect-metadata",
            files={"file": ("c10_sci_model.pdf", io.BytesIO(pdf_v1), "application/pdf")},
            headers=ha,
        )
    assert det.status_code == 200
    assert det.json()["class_name"] == "Class 10"
    assert det.json()["subject"] == "Science"

    # Teacher CANNOT upload model papers (403)
    assert request(
        "POST",
        "/api/model-papers",
        data={"title": "No", "class_name": "Class 10", "subject": "Science", "academic_year": "2025-2026"},
        files={"file": ("m.pdf", io.BytesIO(pdf_v1), "application/pdf")},
        headers=ta,
    ).status_code == 403

    # HOD uploads Class 10 Science Model Paper & Class 12 CS Model Paper
    up1 = request(
        "POST",
        "/api/model-papers",
        data={
            "title": "Class 10 Science Model Paper 1",
            "class_name": "Class 10",
            "subject": "Science",
            "academic_year": "2025-2026",
            "examination_type": "Model Exam",
            "max_marks": "75",
            "duration": "2.5 Hours",
            "notes": "Official department model paper",
        },
        files={"file": ("c10_sci_model.pdf", io.BytesIO(pdf_v1), "application/pdf")},
        headers=ha,
    )
    assert up1.status_code == 201, up1.text
    mp1_id = up1.json()["id"]
    assert up1.json()["max_marks"] == 75
    assert up1.json()["status"] == "Active"

    up2 = request(
        "POST",
        "/api/model-papers",
        data={
            "title": "Class 12 CS Model Paper",
            "class_name": "Class 12",
            "group_id": str(gid),
            "subject_id": str(cs_sid),
            "subject": "Computer Science",
            "academic_year": "2025-2026",
            "examination_type": "Revision Test",
            "max_marks": "70",
            "duration": "3 Hours",
        },
        files={"file": ("c12_cs_model.pdf", io.BytesIO(pdf_v1), "application/pdf")},
        headers=ha,
    )
    assert up2.status_code == 201, up2.text
    mp2_id = up2.json()["id"]

    # Filters work accurately
    assert [p["id"] for p in request("GET", "/api/model-papers?class_name=Class+10&subject=Science", headers=ha).json()] == [mp1_id]
    assert [p["id"] for p in request("GET", f"/api/model-papers?class_name=Class+12&group_id={gid}", headers=ha).json()] == [mp2_id]

    # School isolation: Delta school CANNOT see or access Gamma model papers!
    assert request("GET", "/api/model-papers", headers=hb).json() == []
    assert request("GET", "/api/model-papers", headers=tb).json() == []
    assert request("GET", f"/api/model-papers/{mp1_id}", headers=hb).status_code == 403

    # Preview (PNG) & Download (PDF) work for both HOD and same-school Teacher
    prev_res = request("GET", f"/api/model-papers/{mp1_id}/preview?page=1", headers=ta)
    assert prev_res.status_code == 200
    assert prev_res.headers["content-type"] == "image/png"
    assert prev_res.content[:8] == b"\x89PNG\r\n\x1a\n"

    dl_res = request("GET", f"/api/model-papers/{mp1_id}/download", headers=ta)
    assert dl_res.status_code == 200
    assert dl_res.content[:4] == b"%PDF"

    # Edit metadata
    ed = request("PUT", f"/api/model-papers/{mp1_id}", json={"title": "Class 10 Science Model Paper Revised", "max_marks": 100}, headers=ha)
    assert ed.status_code == 200
    assert ed.json()["title"] == "Class 10 Science Model Paper Revised"
    assert ed.json()["max_marks"] == 100

    # Replace uploaded document
    rep = request(
        "POST",
        f"/api/model-papers/{mp1_id}/replace-file",
        files={"file": ("c10_sci_v2.pdf", io.BytesIO(pdf_v2), "application/pdf")},
        headers=ha,
    )
    assert rep.status_code == 200
    assert rep.json()["original_filename"] == "c10_sci_v2.pdf"

    # Archive: hidden from Teacher, still visible to HOD under Archived!
    arch = request("POST", f"/api/model-papers/{mp1_id}/archive", headers=ha)
    assert arch.status_code == 200
    assert arch.json()["status"] == "Archived"
    assert [p["id"] for p in request("GET", "/api/model-papers", headers=ta).json()] == [mp2_id]
    assert request("GET", f"/api/model-papers/{mp1_id}/download", headers=ta).status_code == 403
    assert [p["id"] for p in request("GET", "/api/model-papers?status=Archived", headers=ha).json()] == [mp1_id]

    # Delete model paper (HOD only)
    assert request("DELETE", f"/api/model-papers/{mp1_id}", headers=ta).status_code == 403
    del_res = request("DELETE", f"/api/model-papers/{mp1_id}", headers=ha)
    assert del_res.status_code == 200
    assert request("GET", f"/api/model-papers/{mp1_id}", headers=ha).status_code == 404
