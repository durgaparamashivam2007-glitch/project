import asyncio
import io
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
    GeneratedCustomQuestion,
    GeneratedPaperItem,
    GeneratedPaperSection,
    GeneratedQuestionPaper,
    GroupSubject,
    PaperGenerationHistory,
    School,
    SchoolGroup,
    SchoolSharingPolicy,
    Syllabus,
    SyllabusChapter,
    SyllabusUnit,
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


def make_syllabus_docx(title: str) -> bytes:
    doc = Document()
    doc.add_paragraph(f"UNIT 1: {title} Fundamentals")
    doc.add_paragraph("Chapter 1: Core Concepts")
    doc.add_paragraph("- Definitions and laws")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.fixture(scope="module", autouse=True)
def seed_two_schools():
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
            GroupSubject,
            SchoolGroup,
            ActivityLog,
            User,
            SchoolSharingPolicy,
            School,
        ]:
            db.query(mdl).delete()
        db.commit()

        sa = School(school_name="School A Higher Secondary")
        sb = School(school_name="School B Matriculation")
        db.add_all([sa, sb])
        db.flush()
        db.add_all(
            [
                SchoolSharingPolicy(school_id=sa.id, sharing_enabled=False),
                SchoolSharingPolicy(school_id=sb.id, sharing_enabled=False),
            ]
        )
        db.add_all(
            [
                User(name="SA Admin", email="admin@a.edu", password_hash=hash_password("Pass@123"), role="School Admin", school_id=sa.id),
                User(name="SA Teacher", email="teacher@a.edu", password_hash=hash_password("Pass@123"), role="Teacher", school_id=sa.id),
                User(name="SB Admin", email="admin@b.edu", password_hash=hash_password("Pass@123"), role="School Admin", school_id=sb.id),
                User(name="SB Teacher", email="teacher@b.edu", password_hash=hash_password("Pass@123"), role="Teacher", school_id=sb.id),
            ]
        )
        db.commit()
        yield {"sa_id": sa.id, "sb_id": sb.id}
    finally:
        db.close()


def login(email: str) -> dict[str, str]:
    res = request("POST", "/api/auth/login", json={"identifier": email, "password": "Pass@123"})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_two_school_flexible_groups_isolation_and_class10_workflow():
    admin_a = login("admin@a.edu")
    teacher_a = login("teacher@a.edu")
    admin_b = login("admin@b.edu")
    teacher_b = login("teacher@b.edu")

    # 1. Verify Class 10 common subjects include Tamil
    c10 = request("GET", "/api/school-groups/class-10-subjects", headers=teacher_a)
    assert c10.status_code == 200
    assert c10.json()["subjects"] == ["Tamil", "English", "Mathematics", "Science", "Social Science"]

    # 2. Teacher CANNOT create/modify groups (403)
    assert request(
        "POST",
        "/api/school-groups",
        json={"group_name": "Hack", "group_code": "H1", "subjects": []},
        headers=teacher_a,
    ).status_code == 403

    # 3. School A configures its own Class 12 groups
    ga1 = request(
        "POST",
        "/api/school-groups",
        json={
            "group_name": "Bio-Maths",
            "group_code": "MPCB",
            "description": "Medical & Engineering Stream",
            "subjects": [
                {"subject_name": "Mathematics", "subject_code": "MAT"},
                {"subject_name": "Physics", "subject_code": "PHY"},
                {"subject_name": "Chemistry", "subject_code": "CHE"},
                {"subject_name": "Biology", "subject_code": "BIO"},
            ],
        },
        headers=admin_a,
    )
    assert ga1.status_code == 201, ga1.text
    ga1_id = ga1.json()["id"]
    bio_subj = next(s for s in ga1.json()["subjects"] if s["subject_name"] == "Biology")

    # Add an inactive group & inactive subject to School A
    ga_inactive = request(
        "POST",
        "/api/school-groups",
        json={
            "group_name": "Legacy Vocational",
            "group_code": "VOC",
            "is_active": False,
            "subjects": [{"subject_name": "Drafting", "subject_code": "DRF"}],
        },
        headers=admin_a,
    )
    assert ga_inactive.status_code == 201
    assert request(
        "POST",
        f"/api/school-groups/{ga1_id}/subjects",
        json={"subject_name": "Archived Subject", "subject_code": "ARC", "is_active": False},
        headers=admin_a,
    ).status_code == 201

    # 4. School B configures DIFFERENT Class 12 groups
    gb1 = request(
        "POST",
        "/api/school-groups",
        json={
            "group_name": "Commerce with Computer Applications",
            "group_code": "COM-CA",
            "subjects": [
                {"subject_name": "Commerce", "subject_code": "COM"},
                {"subject_name": "Accountancy", "subject_code": "ACC"},
                {"subject_name": "Economics", "subject_code": "ECO"},
                {"subject_name": "Computer Applications", "subject_code": "CA"},
            ],
        },
        headers=admin_b,
    )
    assert gb1.status_code == 201, gb1.text
    gb1_id = gb1.json()["id"]
    acc_subj = next(s for s in gb1.json()["subjects"] if s["subject_name"] == "Accountancy")

    # 5. Strict isolation: Teacher A sees ONLY active School A groups & subjects
    ta_groups = request("GET", "/api/school-groups?class_name=Class+12", headers=teacher_a).json()
    assert len(ta_groups) == 1
    assert ta_groups[0]["group_name"] == "Bio-Maths"
    assert all(s["subject_name"] != "Archived Subject" for s in ta_groups[0]["subjects"])

    tb_groups = request("GET", "/api/school-groups?class_name=Class+12", headers=teacher_b).json()
    assert len(tb_groups) == 1
    assert tb_groups[0]["group_name"] == "Commerce with Computer Applications"

    # Cross-school edit/delete blocked (403)
    assert request("PUT", f"/api/school-groups/{gb1_id}", json={"group_name": "Hijack"}, headers=admin_a).status_code == 403
    assert request("DELETE", f"/api/school-groups/{gb1_id}", headers=admin_a).status_code == 403

    # 6. Class 12 syllabus requires valid group & rejects Class 10 / wrong-group / inactive group
    no_grp = request(
        "POST",
        "/api/syllabuses/upload",
        data={"class_name": "Class 12", "subject": "Biology", "academic_year": "2025-2026"},
        files={"file": ("bio.docx", io.BytesIO(make_syllabus_docx("Biology")), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers=teacher_a,
    )
    assert no_grp.status_code == 400

    wrong_school_grp = request(
        "POST",
        "/api/syllabuses/upload",
        data={
            "class_name": "Class 12",
            "group_id": str(gb1_id),
            "subject_id": str(acc_subj["id"]),
            "subject": "Accountancy",
            "academic_year": "2025-2026",
        },
        files={"file": ("acc.docx", io.BytesIO(make_syllabus_docx("Accountancy")), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers=teacher_a,
    )
    assert wrong_school_grp.status_code == 403

    # Valid Class 12 syllabuses for BOTH schools
    syl_a = request(
        "POST",
        "/api/syllabuses/upload",
        data={
            "class_name": "Class 12",
            "group_id": str(ga1_id),
            "subject_id": str(bio_subj["id"]),
            "subject": "Biology",
            "academic_year": "2025-2026",
            "title": "Class 12 Biology Syllabus",
        },
        files={"file": ("bio.docx", io.BytesIO(make_syllabus_docx("Biology")), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers=teacher_a,
    )
    assert syl_a.status_code == 201, syl_a.text
    assert syl_a.json()["group_id"] == ga1_id
    assert syl_a.json()["group_name"] == "Bio-Maths"

    syl_b = request(
        "POST",
        "/api/syllabuses/upload",
        data={
            "class_name": "Class 12",
            "group_id": str(gb1_id),
            "subject_id": str(acc_subj["id"]),
            "subject": "Accountancy",
            "academic_year": "2025-2026",
            "title": "Class 12 Accountancy Syllabus",
        },
        files={"file": ("acc.docx", io.BytesIO(make_syllabus_docx("Accountancy")), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers=teacher_b,
    )
    assert syl_b.status_code == 201, syl_b.text

    # 7. Class 12 blueprints with flexible marks (School A: 70M, School B: 90M)
    bp_a = request(
        "POST",
        "/api/blueprints",
        json={
            "name": "Bio-Maths 70M Blueprint",
            "class_name": "Class 12",
            "group_id": ga1_id,
            "subject_id": bio_subj["id"],
            "subject": "Biology",
            "academic_year": "2025-2026",
            "exam_name": "Public Model",
            "max_marks": 70,
            "duration": "3 Hours",
            "syllabus_id": syl_a.json()["id"],
            "sections": [{"section_name": "PART - I", "question_type": "Long Answer", "num_questions": 7, "marks_per_question": 10, "allow_internal_or": True}],
            "difficulty_distribution": {"Easy": 30, "Medium": 50, "Difficult": 20},
        },
        headers=teacher_a,
    )
    assert bp_a.status_code == 201, bp_a.text
    assert bp_a.json()["group_name"] == "Bio-Maths"

    # Filtered blueprint lookup returns ONLY matching group/subject
    filtered_bps = request("GET", f"/api/blueprints?class_name=Class+12&group_id={ga1_id}&subject_id={bio_subj['id']}", headers=teacher_a).json()
    assert len(filtered_bps) == 1
    assert filtered_bps[0]["name"] == "Bio-Maths 70M Blueprint"

    # 8. Mocked Gemini generation preserves group_id, group_name, and renders group in PDF
    mock_sections = [
        {
            "section_index": 1,
            "questions": [
                {"question_text": f"Explain Biology topic {i}.", "options": [], "or_alternative_text": None, "difficulty": "Medium", "unit_name": "Unit 1", "chapter_name": "Core Concepts"}
                for i in range(1, 8)
            ],
        }
    ]
    with (
        patch("app.routes.generated_papers.get_ai_provider_status", return_value={"configured": True, "active_provider": "gemini", "model": "mock", "message": "ok"}),
        patch("app.routes.generated_papers.generate_paper_questions_ai", return_value=(mock_sections, "gemini:mock")),
    ):
        gp = request(
            "POST",
            "/api/generated-papers/generate-ai",
            json={
                "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
                "class_name": "Class 12",
                "group_id": ga1_id,
                "subject_id": bio_subj["id"],
                "medium": "English",
                "subject": "Biology",
                "exam_name": "Public Model",
                "academic_year": "2025-2026",
                "duration": "3 Hours",
                "max_marks": 70,
                "syllabus_id": syl_a.json()["id"],
                "blueprint_id": bp_a.json()["id"],
                "sections": [{"section_name": "PART - I", "question_type": "Long Answer", "num_questions": 7, "marks_per_question": 10, "allow_internal_or": True}],
            },
            headers=teacher_a,
        )
    assert gp.status_code == 201, gp.text
    assert gp.json()["group_name"] == "Bio-Maths"
    pdf = request("GET", f"/api/generated-papers/{gp.json()['id']}/export/pdf", headers=teacher_a)
    assert pdf.status_code == 200
    d = fitz.open(stream=pdf.content, filetype="pdf")
    txt = "\n".join(p.get_text("text") for p in d)
    d.close()
    assert "Bio-Maths" in txt

    # 9. Unsafe deletion of in-use group or subject is BLOCKED (409); deactivation preserves history
    assert request("DELETE", f"/api/school-groups/{ga1_id}", headers=admin_a).status_code == 409
    assert request("DELETE", f"/api/school-groups/{ga1_id}/subjects/{bio_subj['id']}", headers=admin_a).status_code == 409
    deact = request("PUT", f"/api/school-groups/{ga1_id}", json={"is_active": False}, headers=admin_a)
    assert deact.status_code == 200
    assert request("GET", "/api/school-groups?class_name=Class+12", headers=teacher_a).json() == []
    # Historical paper still retains "Bio-Maths" snapshot!
    assert request("GET", f"/api/generated-papers/{gp.json()['id']}", headers=teacher_a).json()["group_name"] == "Bio-Maths"

    # 10. Class 10 Tamil workflow works WITHOUT any group!
    syl_10 = request(
        "POST",
        "/api/syllabuses/upload",
        data={"class_name": "Class 10", "subject": "Tamil", "academic_year": "2025-2026", "title": "Class 10 Tamil Syllabus"},
        files={"file": ("tamil.docx", io.BytesIO(make_syllabus_docx("Tamil")), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers=teacher_a,
    )
    assert syl_10.status_code == 201, syl_10.text
    assert syl_10.json()["group_id"] is None
    assert syl_10.json()["subject"] == "Tamil"


def test_separate_individual_subjects_validation_and_crud():
    admin_a = login("admin@a.edu")

    # 1. Reject comma-separated combined subject string on group create
    bad_g = request(
        "POST",
        "/api/school-groups",
        json={
            "group_name": "Combined Bad Test",
            "group_code": "BAD1",
            "subjects": [
                {"subject_name": "Commerce, Accountancy, Economics, Business Mathematics and Statistics"}
            ],
        },
        headers=admin_a,
    )
    assert bad_g.status_code == 400
    assert "one subject" in bad_g.json()["detail"].lower()

    # 2. Create a Class 12 group with 5 separate subjects
    five_subjects = [
        {"subject_name": "Tamil", "subject_code": "TAM"},
        {"subject_name": "English", "subject_code": "ENG"},
        {"subject_name": "Commerce", "subject_code": "COM"},
        {"subject_name": "Accountancy", "subject_code": "ACC"},
        {"subject_name": "Economics", "subject_code": "ECO"},
    ]
    g5 = request(
        "POST",
        "/api/school-groups",
        json={
            "group_name": "Commerce Stream",
            "group_code": "COM5",
            "subjects": five_subjects,
        },
        headers=admin_a,
    )
    assert g5.status_code == 201, g5.text
    g5_id = g5.json()["id"]
    assert g5.json()["subject_count"] == 5
    names = [s["subject_name"] for s in g5.json()["subjects"]]
    assert set(names) == {"Tamil", "English", "Commerce", "Accountancy", "Economics"}

    # 3. Reject comma-separated combined string on Add Subject
    bad_add = request(
        "POST",
        f"/api/school-groups/{g5_id}/subjects",
        json={"subject_name": "History, Geography"},
        headers=admin_a,
    )
    assert bad_add.status_code == 400

    # 4. Add one more individual subject -> count becomes 6
    add6 = request(
        "POST",
        f"/api/school-groups/{g5_id}/subjects",
        json={"subject_name": "Business Mathematics and Statistics", "subject_code": "BMS"},
        headers=admin_a,
    )
    assert add6.status_code == 201
    assert add6.json()["subject_count"] == 6

    # 5. Edit one subject -> others remain unchanged
    bms_subj = next(s for s in add6.json()["subjects"] if s["subject_name"] == "Business Mathematics and Statistics")
    edit_res = request(
        "PUT",
        f"/api/school-groups/{g5_id}/subjects/{bms_subj['id']}",
        json={"subject_name": "Business Maths", "subject_code": "BMT"},
        headers=admin_a,
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["subject_count"] == 6
    assert any(s["subject_name"] == "Business Maths" for s in edit_res.json()["subjects"])
    assert any(s["subject_name"] == "Accountancy" for s in edit_res.json()["subjects"])

    # 6. Remove one subject -> count returns to 5, others untouched
    bm_subj = next(s for s in edit_res.json()["subjects"] if s["subject_name"] == "Business Maths")
    del_res = request("DELETE", f"/api/school-groups/{g5_id}/subjects/{bm_subj['id']}", headers=admin_a)
    assert del_res.status_code == 200
    assert del_res.json()["subject_count"] == 5

    # 7. Simulate refresh -> re-fetch persisted data
    refetched = request("GET", f"/api/school-groups/{g5_id}", headers=admin_a)
    assert refetched.status_code == 200
    assert refetched.json()["subject_count"] == 5
    assert set(s["subject_name"] for s in refetched.json()["subjects"]) == {
        "Tamil", "English", "Commerce", "Accountancy", "Economics"
    }
