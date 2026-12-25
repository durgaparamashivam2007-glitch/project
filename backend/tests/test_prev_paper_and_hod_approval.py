import asyncio
import io
import zipfile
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
    GroupSubject,
    PaperApprovalHistory,
    PaperGenerationHistory,
    QuestionPaper,
    School,
    SchoolGroup,
    SchoolSharingPolicy,
    Syllabus,
    SyllabusChapter,
    SyllabusUnit,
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


def make_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 72), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def make_syllabus_docx(title: str) -> bytes:
    doc = Document()
    doc.add_paragraph(f"UNIT 1: {title}")
    doc.add_paragraph("Chapter 1: Fundamentals")
    doc.add_paragraph("- Laws, definitions, and applications")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.fixture(scope="module", autouse=True)
def seed_data():
    db = SessionLocal()
    try:
        for mdl in [
            PaperApprovalHistory,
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
            ExtractedQuestion,
            QuestionPaper,
            SystemNotification,
            GroupSubject,
            SchoolGroup,
            ActivityLog,
            User,
            SchoolSharingPolicy,
            School,
        ]:
            db.query(mdl).delete()
        db.commit()

        sa = School(school_name="Alpha Higher Secondary")
        sb = School(school_name="Beta Matriculation")
        db.add_all([sa, sb])
        db.flush()
        db.add_all(
            [
                SchoolSharingPolicy(school_id=sa.id, sharing_enabled=False),
                SchoolSharingPolicy(school_id=sb.id, sharing_enabled=False),
            ]
        )

        ta = User(name="Alpha Teacher", email="t@alpha.edu", password_hash=hash_password("Pass@123"), role="Teacher", school_id=sa.id)
        ha = User(name="Alpha HOD", email="h@alpha.edu", password_hash=hash_password("Pass@123"), role="HOD", school_id=sa.id)
        adm_a = User(name="Alpha Admin", email="a@alpha.edu", password_hash=hash_password("Pass@123"), role="School Admin", school_id=sa.id)
        hb = User(name="Beta HOD", email="h@beta.edu", password_hash=hash_password("Pass@123"), role="HOD", school_id=sb.id)
        tb = User(name="Beta Teacher", email="t@beta.edu", password_hash=hash_password("Pass@123"), role="Teacher", school_id=sb.id)
        db.add_all([ta, ha, adm_a, hb, tb])
        db.commit()
        yield {"sa_id": sa.id, "sb_id": sb.id, "ta_id": ta.id, "ha_id": ha.id}
    finally:
        db.close()


def login(email: str) -> dict[str, str]:
    res = request("POST", "/api/auth/login", json={"identifier": email, "password": "Pass@123"})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_full_previous_paper_detection_and_all_modes_hod_approval(seed_data):
    ta = login("t@alpha.edu")
    ha = login("h@alpha.edu")
    adm_a = login("a@alpha.edu")
    hb = login("h@beta.edu")
    tb = login("t@beta.edu")

    # Configure Class 12 Bio-Maths group in Alpha School
    grp = request(
        "POST",
        "/api/school-groups",
        json={
            "group_name": "Bio-Maths",
            "group_code": "BM01",
            "subjects": [
                {"subject_name": "Physics", "subject_code": "PHY"},
                {"subject_name": "Chemistry", "subject_code": "CHE"},
            ],
        },
        headers=adm_a,
    )
    assert grp.status_code == 201, grp.text
    gid = grp.json()["id"]
    phy_sid = next(s["id"] for s in grp.json()["subjects"] if s["subject_name"] == "Physics")

    # 1. Auto-detect Class 10 Mathematics paper
    c10_pdf = make_pdf(
        "Tamil Nadu State Board Samacheer Kalvi\n"
        "SSLC Class 10 Quarterly Examination 2025-2026\n"
        "Subject: Mathematics\n"
        "1. Solve x^2 - 5x + 6 = 0 [2 Marks]\n"
    )
    with patch("app.services.paper_detector.get_ai_provider_status", return_value={"configured": False}):
        det10 = request(
            "POST",
            "/api/papers/detect-metadata",
            files={"file": ("sslc_maths_2025.pdf", io.BytesIO(c10_pdf), "application/pdf")},
            headers=ta,
        )
    assert det10.status_code == 200, det10.text
    assert det10.json()["class_name"] == "Class 10"
    assert det10.json()["subject"] == "Mathematics"

    # 2. Auto-detect Class 12 Bio-Maths Physics paper
    c12_pdf = make_pdf(
        "Tamil Nadu State Board HSC\n"
        "Class 12 Bio-Maths Model Exam 2025-2026\n"
        "Subject: Physics\n"
        "1. State Coulomb's Law. [3 Marks]\n"
    )
    with patch("app.services.paper_detector.get_ai_provider_status", return_value={"configured": False}):
        det12 = request(
            "POST",
            "/api/papers/detect-metadata",
            files={"file": ("hsc_physics.pdf", io.BytesIO(c12_pdf), "application/pdf")},
            headers=ta,
        )
    assert det12.status_code == 200, det12.text
    assert det12.json()["class_name"] == "Class 12"
    assert det12.json()["subject"] == "Physics"
    assert det12.json()["group_id"] == gid

    # 3. Uncertain detection flags uncertain=True
    uncertain_pdf = make_pdf("General notes without exam headers or class details.")
    with patch("app.services.paper_detector.get_ai_provider_status", return_value={"configured": False}):
        det_u = request(
            "POST",
            "/api/papers/detect-metadata",
            files={"file": ("unknown_doc.pdf", io.BytesIO(uncertain_pdf), "application/pdf")},
            headers=ta,
        )
    assert det_u.status_code == 200
    assert det_u.json()["uncertain"] is True

    # 4. Upload Class 10 & Class 12 papers with confirmed metadata (auto_extract=False for speed)
    up10 = request(
        "POST",
        "/api/papers/upload",
        data={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Mathematics",
            "academic_year": "2025-2026",
            "examination_type": "Quarterly",
            "school_id": str(seed_data["sa_id"]),
            "auto_extract": "false",
        },
        files={"file": ("c10_math_prev.pdf", io.BytesIO(c10_pdf), "application/pdf")},
        headers=ta,
    )
    assert up10.status_code == 201, up10.text
    p10_id = up10.json()["id"]

    up12 = request(
        "POST",
        "/api/papers/upload",
        data={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 12",
            "group_id": str(gid),
            "subject_id": str(phy_sid),
            "medium": "English",
            "subject": "Physics",
            "academic_year": "2025-2026",
            "examination_type": "Model Exam",
            "school_id": str(seed_data["sa_id"]),
            "auto_extract": "false",
        },
        files={"file": ("c12_phy_prev.pdf", io.BytesIO(c12_pdf), "application/pdf")},
        headers=ta,
    )
    assert up12.status_code == 201, up12.text
    p12_id = up12.json()["id"]

    # Verify strict filtering by class/group/subject
    f12 = request("GET", f"/api/papers?class_name=Class+12&group_id={gid}&subject=Physics", headers=ta)
    assert f12.status_code == 200
    assert [p["id"] for p in f12.json()["items"]] == [p12_id]

    # Seed approved question for Option 2 (Question Bank)
    db = SessionLocal()
    q_bank = ExtractedQuestion(
        paper_id=p10_id,
        school_id=seed_data["sa_id"],
        order_index=1,
        question_number="1",
        question_text="Find the roots of x^2 - 7x + 10 = 0.",
        marks=10,
        question_type="Long Answer",
        status="Approved",
    )
    db.add(q_bank)
    db.commit()
    db.refresh(q_bank)
    q_bank_id = q_bank.id
    db.close()

    # Upload Class 10 Math Syllabus & create 10M Blueprint
    syl10 = request(
        "POST",
        "/api/syllabuses/upload",
        data={"class_name": "Class 10", "subject": "Mathematics", "academic_year": "2025-2026", "title": "Class 10 Math Syl"},
        files={"file": ("m10.docx", io.BytesIO(make_syllabus_docx("Algebra")), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers=ta,
    )
    assert syl10.status_code == 201, syl10.text
    syl10_id = syl10.json()["id"]

    bp10 = request(
        "POST",
        "/api/blueprints",
        json={
            "name": "C10 10M Quick Test",
            "class_name": "Class 10",
            "subject": "Mathematics",
            "academic_year": "2025-2026",
            "exam_name": "Quick Test",
            "max_marks": 10,
            "duration": "1 Hour",
            "syllabus_id": syl10_id,
            "sections": [
                {"section_name": "PART - I", "question_type": "Long Answer", "num_questions": 1, "marks_per_question": 10, "allow_internal_or": True}
            ],
            "difficulty_distribution": {"Easy": 30, "Medium": 50, "Difficult": 20},
        },
        headers=ta,
    )
    assert bp10.status_code == 201, bp10.text
    bp10_id = bp10.json()["id"]

    # 5. Reject mixing Class 12 previous paper into Class 10 generation
    with patch("app.routes.generated_papers.get_ai_provider_status", return_value={"configured": True, "active_provider": "gemini", "model": "mock", "message": "ok"}):
        mismatch = request(
            "POST",
            "/api/generated-papers/generate-from-previous-papers",
            json={
                "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
                "class_name": "Class 10",
                "medium": "English",
                "subject": "Mathematics",
                "exam_name": "Mismatch Test",
                "academic_year": "2025-2026",
                "duration": "1 Hour",
                "max_marks": 10,
                "syllabus_id": syl10_id,
                "blueprint_id": bp10_id,
                "previous_paper_ids": [p12_id],
            },
            headers=ta,
        )
    assert mismatch.status_code == 400
    assert "class mismatch" in mismatch.json()["detail"].lower()

    # 6. Option 1: Generate fresh paper from Class 10 previous paper
    captured_prompt = {}

    def fake_prev_ai(**kwargs):
        captured_prompt.update(kwargs)
        return (
            [
                {
                    "section_index": 1,
                    "questions": [
                        {
                            "question_text": "Solve the fresh quadratic equation y^2 - 9y + 20 = 0 using factorization.",
                            "options": [],
                            "or_alternative_text": "Derive the quadratic formula and apply it to 2x^2 - 7x + 3 = 0.",
                            "difficulty": "Medium",
                            "unit_name": "Unit 1",
                            "chapter_name": "Fundamentals",
                        }
                    ],
                }
            ],
            "gemini:mock-prev",
        )

    with (
        patch("app.routes.generated_papers.get_ai_provider_status", return_value={"configured": True, "active_provider": "gemini", "model": "mock", "message": "ok"}),
        patch("app.routes.generated_papers.generate_paper_from_previous_papers_ai", side_effect=fake_prev_ai),
    ):
        opt1 = request(
            "POST",
            "/api/generated-papers/generate-from-previous-papers",
            json={
                "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
                "class_name": "Class 10",
                "medium": "English",
                "subject": "Mathematics",
                "exam_name": "Fresh Pattern Model",
                "academic_year": "2025-2026",
                "duration": "1 Hour",
                "max_marks": 10,
                "syllabus_id": syl10_id,
                "blueprint_id": bp10_id,
                "previous_paper_ids": [p10_id],
            },
            headers=ta,
        )
    assert opt1.status_code == 201, opt1.text
    opt1_id = opt1.json()["id"]
    assert opt1.json()["generation_mode"] == "previous_papers"
    assert opt1.json()["paper_status"] == "Draft"
    assert opt1.json()["source_previous_paper_ids"] == [p10_id]
    assert "c10_math_prev.pdf" in captured_prompt["previous_papers_summary"]
    assert "y^2 - 9y + 20 = 0" in opt1.json()["sections"][0]["custom_questions"][0]["question_text"]

    # 7. Option 2: Approved Question Bank paper (generation logic unchanged)
    opt2 = request(
        "POST",
        "/api/generated-papers",
        json={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Mathematics",
            "exam_name": "Bank Model",
            "academic_year": "2025-2026",
            "duration": "1 Hour",
            "max_marks": 10,
            "generation_mode": "question_bank",
            "blueprint_id": bp10_id,
            "sections": [
                {
                    "section_name": "PART - I",
                    "question_type": "Long Answer",
                    "num_questions": 1,
                    "marks_per_question": 10,
                    "allow_internal_or": True,
                    "items": [{"question_id": q_bank_id}],
                }
            ],
        },
        headers=ta,
    )
    assert opt2.status_code == 201, opt2.text
    opt2_id = opt2.json()["id"]
    assert opt2.json()["paper_status"] == "Draft"

    # 8. Option 3: Syllabus & Blueprint AI paper (generation logic unchanged)
    with (
        patch("app.routes.generated_papers.get_ai_provider_status", return_value={"configured": True, "active_provider": "gemini", "model": "mock", "message": "ok"}),
        patch(
            "app.routes.generated_papers.generate_paper_questions_ai",
            return_value=(
                [{"section_index": 1, "questions": [{"question_text": "Explain Algebra identities with examples.", "options": [], "or_alternative_text": None, "difficulty": "Easy", "unit_name": "Unit 1", "chapter_name": "Fundamentals"}]}],
                "gemini:mock-syl",
            ),
        ),
    ):
        opt3 = request(
            "POST",
            "/api/generated-papers/generate-ai",
            json={
                "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
                "class_name": "Class 10",
                "medium": "English",
                "subject": "Mathematics",
                "exam_name": "Syllabus AI Model",
                "academic_year": "2025-2026",
                "duration": "1 Hour",
                "max_marks": 10,
                "syllabus_id": syl10_id,
                "blueprint_id": bp10_id,
                "sections": [
                    {"section_name": "PART - I", "question_type": "Long Answer", "num_questions": 1, "marks_per_question": 10, "allow_internal_or": True}
                ],
            },
            headers=ta,
        )
    assert opt3.status_code == 201, opt3.text
    opt3_id = opt3.json()["id"]

    # 9. Common Teacher Review -> Submit -> HOD Decision -> Edit Locks across ALL 3 methods!
    for pid in (opt1_id, opt2_id, opt3_id):
        sub = request("POST", f"/api/generated-papers/{pid}/submit-to-hod", headers=ta)
        assert sub.status_code == 200, sub.text
        assert sub.json()["paper_status"] == "Pending HOD Approval"
        assert sub.json()["is_locked"] is True

        # Locked from teacher edit & delete while Pending HOD Approval
        assert request("PUT", f"/api/generated-papers/{pid}", json={"paper_heading": "Tamper"}, headers=ta).status_code == 409
        assert request("DELETE", f"/api/generated-papers/{pid}", headers=ta).status_code == 409

        # RBAC: Teacher cannot approve own paper; Beta HOD cannot approve Alpha paper
        assert request("POST", f"/api/generated-papers/{pid}/hod-decision", json={"decision": "Approved"}, headers=ta).status_code == 403
        assert request("POST", f"/api/generated-papers/{pid}/hod-decision", json={"decision": "Approved"}, headers=hb).status_code == 403

    # Test Return for Correction on Option 1 (comment required!)
    bad_ret = request("POST", f"/api/generated-papers/{opt1_id}/hod-decision", json={"decision": "Returned for Correction", "comment": ""}, headers=ha)
    assert bad_ret.status_code == 400
    ret = request("POST", f"/api/generated-papers/{opt1_id}/hod-decision", json={"decision": "Returned for Correction", "comment": "Clarify question steps"}, headers=ha)
    assert ret.status_code == 200
    assert ret.json()["paper_status"] == "Returned for Correction"
    assert ret.json()["is_locked"] is False

    # Teacher edits returned paper, re-submits, HOD approves!
    ed = request("PUT", f"/api/generated-papers/{opt1_id}", json={"paper_heading": "FRESH PATTERN MODEL V2"}, headers=ta)
    assert ed.status_code == 200
    resub = request("POST", f"/api/generated-papers/{opt1_id}/submit-to-hod", headers=ta)
    assert resub.status_code == 200
    appr1 = request("POST", f"/api/generated-papers/{opt1_id}/hod-decision", json={"decision": "Approved", "comment": "Well structured"}, headers=ha)
    assert appr1.status_code == 200
    assert appr1.json()["paper_status"] == "Approved"
    assert appr1.json()["is_locked"] is True
    assert len(appr1.json()["approval_history"]) == 4  # Submitted -> Returned -> Submitted -> Approved

    # Approved paper cannot be edited or deleted!
    assert request("PUT", f"/api/generated-papers/{opt1_id}", json={"paper_heading": "Hack"}, headers=ta).status_code == 409
    assert request("DELETE", f"/api/generated-papers/{opt1_id}", headers=ta).status_code == 409

    # Test Approve on Option 2 & Reject on Option 3
    appr2 = request("POST", f"/api/generated-papers/{opt2_id}/hod-decision", json={"decision": "Approved", "comment": "Approved bank paper"}, headers=ha)
    assert appr2.status_code == 200
    rej3 = request("POST", f"/api/generated-papers/{opt3_id}/hod-decision", json={"decision": "Rejected", "comment": "Too easy for model exam"}, headers=ha)
    assert rej3.status_code == 200
    assert rej3.json()["paper_status"] == "Rejected"

    # 10. Download Approved Option 1 paper in PDF, DOCX, PNG, and JPG!
    pdf_res = request("GET", f"/api/generated-papers/{opt1_id}/export/pdf", headers=ta)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:4] == b"%PDF"

    docx_res = request("GET", f"/api/generated-papers/{opt1_id}/export/docx", headers=ta)
    assert docx_res.status_code == 200
    assert docx_res.content[:2] == b"PK"

    png_res = request("GET", f"/api/generated-papers/{opt1_id}/export/images?format=png", headers=ta)
    assert png_res.status_code == 200
    assert png_res.headers["content-type"] in {"image/png", "application/zip"}
    if png_res.headers["content-type"] == "image/png":
        assert png_res.content[:8] == b"\x89PNG\r\n\x1a\n"
    else:
        with zipfile.ZipFile(io.BytesIO(png_res.content)) as zf:
            assert any(n.endswith(".png") for n in zf.namelist())

    jpg_res = request("GET", f"/api/generated-papers/{opt1_id}/export/images?format=jpg", headers=ta)
    assert jpg_res.status_code == 200
    assert jpg_res.headers["content-type"] in {"image/jpeg", "application/zip"}
    if jpg_res.headers["content-type"] == "image/jpeg":
        assert jpg_res.content[:2] == b"\xff\xd8"
    else:
        with zipfile.ZipFile(io.BytesIO(jpg_res.content)) as zf:
            assert any(n.endswith(".jpg") for n in zf.namelist())

    # Cross-school teacher cannot access Alpha's approved paper
    assert request("GET", f"/api/generated-papers/{opt1_id}", headers=tb).status_code == 403


def test_digitisation_verification_separated_from_hod_paper_approval(seed_data):
    from app.services.ocr_quality import assess_question_quality

    ta = login("t@alpha.edu")
    ha = login("h@alpha.edu")

    # 1. OCR quality flags clear vs doubtful questions accurately
    flag_clear, reasons_clear = assess_question_quality(
        question_number="1",
        question_text="Define Newton's second law of motion and write its SI unit.",
        question_type="Short Answer",
        marks=2,
        options=[],
        extraction_source="PyMuPDF Digital",
        seen_numbers=set(),
    )
    assert flag_clear == "Clear"
    assert reasons_clear == []

    flag_doubt, reasons_doubt = assess_question_quality(
        question_number="2",
        question_text="Find x ??",
        question_type="MCQ",
        marks=1,
        options=[{"label": "A)", "text": "1"}],
        extraction_source="RapidOCR Scan",
        seen_numbers=set(),
    )
    assert flag_doubt == "Doubtful"
    assert len(reasons_doubt) >= 2

    # 2. Seed paper with 2 Clear + 2 Doubtful digitised questions
    db = SessionLocal()
    paper = QuestionPaper(
        filename="dig_sep_test.pdf",
        original_filename="dig_sep_test.pdf",
        board_name="Tamil Nadu State Board (Samacheer Kalvi)",
        class_name="Class 10",
        medium="English",
        subject="Science",
        academic_year="2025-2026",
        examination_type="Quarterly",
        school_id=seed_data["sa_id"],
        uploaded_by=seed_data["ta_id"],
        file_type="PDF",
        file_size=1024,
        file_path="uploads/dig_sep_test.pdf",
        status="In review",
    )
    db.add(paper)
    db.flush()
    qc1 = ExtractedQuestion(paper_id=paper.id, school_id=seed_data["sa_id"], order_index=1, question_number="1", question_text="State Ohm's law clearly with formula.", marks=2, question_type="Short Answer", status="Pending Review", verification_flag="Clear")
    qc2 = ExtractedQuestion(paper_id=paper.id, school_id=seed_data["sa_id"], order_index=2, question_number="2", question_text="Differentiate between mitosis and meiosis.", marks=3, question_type="Short Answer", status="Pending Review", verification_flag="Clear")
    qd1 = ExtractedQuestion(paper_id=paper.id, school_id=seed_data["sa_id"], order_index=3, question_number="3", question_text="F=??", marks=1, question_type="MCQ", status="Pending Review", verification_flag="Doubtful", doubtful_reasons_json='["Very short text", "Missing MCQ options"]')
    qd2 = ExtractedQuestion(paper_id=paper.id, school_id=seed_data["sa_id"], order_index=4, question_number="4", question_text="Solve x □ y = 5", marks=2, question_type="Short Answer", status="Pending Review", verification_flag="Doubtful", doubtful_reasons_json='["Garbled OCR symbol"]')
    db.add_all([qc1, qc2, qd1, qd2])
    db.commit()
    paper_id = paper.id
    qd1_id, qd2_id = qd1.id, qd2.id
    db.close()

    # 3. Filter doubtful digitised questions for Teacher verification
    doubt_list = request("GET", f"/api/questions?paper_id={paper_id}&verification_flag=Doubtful", headers=ta)
    assert doubt_list.status_code == 200
    assert len(doubt_list.json()) == 2

    # 4. Digitised OCR questions MUST NOT be submitted to HOD!
    sub_blocked = request("POST", f"/api/questions/{qd1_id}/submit", headers=ta)
    assert sub_blocked.status_code == 400
    assert "not sent to the hod" in sub_blocked.json()["detail"].lower()

    bulk_blocked = request("POST", f"/api/papers/{paper_id}/questions/submit", headers=ta)
    assert bulk_blocked.status_code == 400

    # 5. Teacher bulk-verifies all CLEAR questions -> 2 verified, doubtful remain Pending!
    v_clear = request("POST", f"/api/papers/{paper_id}/questions/teacher-verify-clear", headers=ta)
    assert v_clear.status_code == 200, v_clear.text
    assert v_clear.json()["verified_count"] == 2

    # 6. Teacher edits & accepts doubtful question #1, rejects doubtful question #2
    ed1 = request("PUT", f"/api/questions/{qd1_id}", json={"question_text": "State the formula for Force in terms of mass and acceleration.", "question_type": "Short Answer", "marks": 2}, headers=ta)
    assert ed1.status_code == 200
    acc1 = request("POST", f"/api/questions/{qd1_id}/teacher-verify", json={"decision": "Approved", "note": "Verified against page 1 image."}, headers=ta)
    assert acc1.status_code == 200, acc1.text
    assert acc1.json()["status"] == "Approved"
    assert acc1.json()["verification_flag"] == "Clear"
    assert acc1.json()["teacher_verified_by_name"] == "Alpha Teacher"

    rej2 = request("POST", f"/api/questions/{qd2_id}/teacher-verify", json={"decision": "Rejected", "note": "Illegible scan"}, headers=ta)
    assert rej2.status_code == 200
    assert rej2.json()["status"] == "Rejected"

    # 7. HOD overview tracks ONLY newly generated question paper approval metrics!
    hod_ov = request("GET", "/api/hod/overview", headers=ha)
    assert hod_ov.status_code == 200, hod_ov.text
    ov = hod_ov.json()
    assert ov["total_generated_papers"] >= 3
    assert ov["approved_papers"] >= 2
    assert ov["rejected_papers"] >= 1
    assert ov["pending_reviews"] == ov["pending_paper_approvals"]

