import asyncio
import io
from pathlib import Path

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
def seed_data():
    db = SessionLocal()
    try:
        for mdl in [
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

        sa = School(school_name="Zeta Higher Secondary")
        db.add(sa)
        db.flush()
        db.add(SchoolSharingPolicy(school_id=sa.id, sharing_enabled=False))

        t1 = User(name="Teacher One", email="t1@zeta.edu", password_hash=hash_password("Pass@123"), role="Teacher", school_id=sa.id)
        t2 = User(name="Teacher Two", email="t2@zeta.edu", password_hash=hash_password("Pass@123"), role="Teacher", school_id=sa.id)
        adm = User(name="School Admin", email="adm@zeta.edu", password_hash=hash_password("Pass@123"), role="School Admin", school_id=sa.id)
        db.add_all([t1, t2, adm])
        db.commit()
        yield {"sa_id": sa.id, "t1_id": t1.id, "t2_id": t2.id}
    finally:
        db.close()


def login(email: str) -> dict[str, str]:
    res = request("POST", "/api/auth/login", json={"identifier": email, "password": "Pass@123"})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_source_grouping_metadata_and_same_filename_separation(seed_data):
    t1 = login("t1@zeta.edu")
    adm = login("adm@zeta.edu")

    grp = request(
        "POST",
        "/api/school-groups",
        json={
            "group_name": "Bio-Maths",
            "group_code": "BMZ",
            "subjects": [{"subject_name": "Physics", "subject_code": "PHY"}],
        },
        headers=adm,
    )
    assert grp.status_code == 201
    gid = grp.json()["id"]
    sid = grp.json()["subjects"][0]["id"]

    pdf_bytes = make_pdf("Physics test question")

    # Upload TWO distinct papers with the EXACT same filename & subject!
    up_a = request(
        "POST",
        "/api/papers/upload",
        data={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 12",
            "group_id": str(gid),
            "subject_id": str(sid),
            "medium": "English",
            "subject": "Physics",
            "academic_year": "2025-2026",
            "examination_type": "Quarterly",
            "school_id": str(seed_data["sa_id"]),
            "auto_extract": "false",
        },
        files={"file": ("same_name.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        headers=t1,
    )
    up_b = request(
        "POST",
        "/api/papers/upload",
        data={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 12",
            "group_id": str(gid),
            "subject_id": str(sid),
            "medium": "English",
            "subject": "Physics",
            "academic_year": "2025-2026",
            "examination_type": "Half Yearly",
            "school_id": str(seed_data["sa_id"]),
            "auto_extract": "false",
        },
        files={"file": ("same_name.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        headers=t1,
    )
    assert up_a.status_code == 201 and up_b.status_code == 201
    pa_id = up_a.json()["id"]
    pb_id = up_b.json()["id"]
    assert pa_id != pb_id

    # Seed 3 accepted questions on Paper A and 2 accepted questions on Paper B
    db = SessionLocal()
    for i in range(1, 4):
        db.add(ExtractedQuestion(paper_id=pa_id, school_id=seed_data["sa_id"], order_index=i, page_number=i, question_number=str(i), question_text=f"Paper A accepted Q{i}", marks=2, question_type="Short Answer", status="Approved"))
    for i in range(1, 3):
        db.add(ExtractedQuestion(paper_id=pb_id, school_id=seed_data["sa_id"], order_index=i, page_number=1, question_number=str(i), question_text=f"Paper B accepted Q{i}", marks=3, question_type="Short Answer", status="Approved"))
    db.commit()
    db.close()

    bank = request("GET", "/api/questions/bank", headers=t1).json()
    grouped: dict[int, list] = {}
    for q in bank:
        grouped.setdefault(q["paper_id"], []).append(q)
        assert q["group_name"] == "Bio-Maths"
        assert q["class_name"] == "Class 12"
        assert q["academic_year"] == "2025-2026"

    assert len(grouped[pa_id]) == 3
    assert len(grouped[pb_id]) == 2
    assert set(grouped.keys()) == {pa_id, pb_id}


def test_teacher_delete_uploaded_papers_and_history_protection(seed_data):
    t1 = login("t1@zeta.edu")
    t2 = login("t2@zeta.edu")

    pdf_bytes = make_pdf("Temporary uploaded paper")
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
            "school_id": str(seed_data["sa_id"]),
            "auto_extract": "false",
        },
        files={"file": ("temp_del.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        headers=t1,
    )
    assert up.status_code == 201
    temp_id = up.json()["id"]

    # Simulate 'In review' with unapproved OCR question
    db = SessionLocal()
    p_row = db.query(QuestionPaper).filter(QuestionPaper.id == temp_id).first()
    p_row.status = "In review"
    disk_path = Path(p_row.file_path)
    db.add(ExtractedQuestion(paper_id=temp_id, school_id=seed_data["sa_id"], order_index=1, question_number="1", question_text="Temp OCR question", marks=2, question_type="Short Answer", status="Pending Review"))
    db.commit()
    db.close()

    # Another teacher CANNOT delete Teacher One's paper (403)
    assert request("DELETE", f"/api/papers/{temp_id}", headers=t2).status_code == 403

    # Uploader CAN delete even in 'In review' status!
    del_res = request("DELETE", f"/api/papers/{temp_id}", headers=t1)
    assert del_res.status_code == 200, del_res.text
    assert del_res.json()["archived_for_history"] is False
    assert del_res.json()["deleted_by"] == "Teacher One"

    # Disappears from active list immediately & disk file + unapproved OCR rows cleaned up
    active_ids = [p["id"] for p in request("GET", "/api/papers", headers=t1).json()["items"]]
    assert temp_id not in active_ids
    assert not disk_path.exists()

    db = SessionLocal()
    assert db.query(ExtractedQuestion).filter(ExtractedQuestion.paper_id == temp_id).count() == 0
    rec = db.query(QuestionPaper).filter(QuestionPaper.id == temp_id).first()
    assert rec.is_deleted is True
    assert rec.deleted_by == seed_data["t1_id"]
    assert rec.deleted_at is not None
    db.close()

    # Paper with Approved Question Bank items -> soft-archived safely!
    up_hist = request(
        "POST",
        "/api/papers/upload",
        data={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Science",
            "academic_year": "2025-2026",
            "examination_type": "Half Yearly",
            "school_id": str(seed_data["sa_id"]),
            "auto_extract": "false",
        },
        files={"file": ("hist_paper.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        headers=t1,
    )
    assert up_hist.status_code == 201
    hist_id = up_hist.json()["id"]

    db = SessionLocal()
    db.add(ExtractedQuestion(paper_id=hist_id, school_id=seed_data["sa_id"], order_index=1, question_number="1", question_text="Preserved accepted science question", marks=5, question_type="Long Answer", status="Approved"))
    db.commit()
    db.close()

    del_hist = request("DELETE", f"/api/papers/{hist_id}", headers=t1)
    assert del_hist.status_code == 200, del_hist.text
    assert del_hist.json()["archived_for_history"] is True

    # Gone from active uploaded papers list, but Question Bank record remains intact!
    assert hist_id not in [p["id"] for p in request("GET", "/api/papers", headers=t1).json()["items"]]
    bank_texts = [q["question_text"] for q in request("GET", "/api/questions/bank", headers=t1).json()]
    assert "Preserved accepted science question" in bank_texts
