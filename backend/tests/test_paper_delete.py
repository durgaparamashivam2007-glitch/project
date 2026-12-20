import asyncio
import io
from pathlib import Path
import httpx
import pytest

from app.database import SessionLocal
from app.main import app
from app.models import (
    ActivityLog,
    ExtractedQuestion,
    QuestionDuplicateReview,
    QuestionPaper,
    School,
    SchoolSharingPolicy,
    User,
)
from app.services.auth_service import hash_password

VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"


def request(method: str, url: str, **kwargs) -> httpx.Response:
    async def _send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as async_client:
            return await async_client.request(method, url, **kwargs)

    return asyncio.run(_send())


@pytest.fixture(scope="module", autouse=True)
def seed_delete_test_db():
    db = SessionLocal()
    try:
        db.query(ActivityLog).delete()
        db.query(QuestionDuplicateReview).delete()
        db.query(ExtractedQuestion).delete()
        db.query(QuestionPaper).delete()
        db.query(User).delete()
        db.query(SchoolSharingPolicy).delete()
        db.query(School).delete()
        db.commit()

        s1 = School(school_name="Delete Test School 1")
        s2 = School(school_name="Delete Test School 2")
        db.add_all([s1, s2])
        db.flush()

        db.add_all(
            [
                User(
                    name="Del Platform Admin",
                    email="padmin@del.edu",
                    password_hash=hash_password("Secret@123"),
                    role="Platform Admin",
                    school_id=None,
                ),
                User(
                    name="Del School 1 Admin",
                    email="s1admin@del.edu",
                    password_hash=hash_password("Secret@123"),
                    role="School Admin",
                    school_id=s1.id,
                ),
                User(
                    name="Del Teacher A",
                    email="t1a@del.edu",
                    password_hash=hash_password("Secret@123"),
                    role="Teacher",
                    school_id=s1.id,
                ),
                User(
                    name="Del Teacher B",
                    email="t1b@del.edu",
                    password_hash=hash_password("Secret@123"),
                    role="Teacher",
                    school_id=s1.id,
                ),
                User(
                    name="Del HOD 1",
                    email="hod1@del.edu",
                    password_hash=hash_password("Secret@123"),
                    role="HOD",
                    school_id=s1.id,
                ),
                User(
                    name="Del School 2 Admin",
                    email="s2admin@del.edu",
                    password_hash=hash_password("Secret@123"),
                    role="School Admin",
                    school_id=s2.id,
                ),
                User(
                    name="Del Teacher 2",
                    email="t2@del.edu",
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


def upload_sample(headers: dict[str, str], school_id: int, filename: str) -> dict:
    res = request(
        "POST",
        "/api/papers/upload",
        data={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Mathematics",
            "academic_year": "2025-2026",
            "examination_type": "Quarterly",
            "school_id": str(school_id),
            "auto_extract": "false",
        },
        files={"file": (filename, io.BytesIO(VALID_PDF_BYTES), "application/pdf")},
        headers=headers,
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_delete_permissions_status_guards_and_file_cleanup(seed_delete_test_db):
    s1_id = seed_delete_test_db["s1_id"]
    s2_id = seed_delete_test_db["s2_id"]

    t1a = login_headers("t1a@del.edu")
    t1b = login_headers("t1b@del.edu")
    hod1 = login_headers("hod1@del.edu")
    sa1 = login_headers("s1admin@del.edu")
    sa2 = login_headers("s2admin@del.edu")
    t2 = login_headers("t2@del.edu")
    padmin = login_headers("padmin@del.edu")

    paper_a = upload_sample(t1a, s1_id, "teacher_a_mistake.pdf")
    pid = paper_a["id"]

    # Confirm physical file exists on disk before deletion
    db = SessionLocal()
    try:
        db_paper = db.query(QuestionPaper).filter(QuestionPaper.id == pid).first()
        disk_path = Path(db_paper.file_path)
        assert disk_path.exists()
    finally:
        db.close()

    # Non-owners, cross-school users, and HOD must be rejected with 403
    assert request("DELETE", f"/api/papers/{pid}", headers=t1b).status_code == 403
    assert request("DELETE", f"/api/papers/{pid}", headers=hod1).status_code == 403
    assert request("DELETE", f"/api/papers/{pid}", headers=sa2).status_code == 403
    assert request("DELETE", f"/api/papers/{pid}", headers=t2).status_code == 403

    # Owner Teacher can delete their own 'Uploaded' paper
    del_ok = request("DELETE", f"/api/papers/{pid}", headers=t1a)
    assert del_ok.status_code == 200, del_ok.text
    assert "deleted successfully" in del_ok.json()["message"].lower()

    # Physical file and DB record are both removed
    assert not disk_path.exists()
    assert request("GET", f"/api/papers/{pid}", headers=t1a).status_code == 404
    assert request("DELETE", f"/api/papers/{pid}", headers=t1a).status_code == 404

    # Stats updated automatically (0 papers for Teacher A)
    assert request("GET", "/api/papers", headers=t1a).json()["stats"]["total_uploaded"] == 0

    # Papers 'In review' or 'Approved' cannot be deleted
    paper_review = upload_sample(t1a, s1_id, "under_review.pdf")
    db = SessionLocal()
    try:
        p_rev = db.query(QuestionPaper).filter(QuestionPaper.id == paper_review["id"]).first()
        p_rev.status = "In review"
        db.commit()
    finally:
        db.close()

    assert request("DELETE", f"/api/papers/{paper_review['id']}", headers=t1a).status_code == 409
    assert request("DELETE", f"/api/papers/{paper_review['id']}", headers=sa1).status_code == 409
    assert request("DELETE", f"/api/papers/{paper_review['id']}", headers=padmin).status_code == 409

    # School Admin can delete an 'Uploaded' paper in their own school
    paper_sa = upload_sample(t1b, s1_id, "sa_cleanup.pdf")
    assert request("DELETE", f"/api/papers/{paper_sa['id']}", headers=sa2).status_code == 403
    assert request("DELETE", f"/api/papers/{paper_sa['id']}", headers=sa1).status_code == 200

    # Platform Admin can delete an 'Uploaded' paper in any school
    paper_pa = upload_sample(t2, s2_id, "pa_cleanup.pdf")
    assert request("DELETE", f"/api/papers/{paper_pa['id']}", headers=padmin).status_code == 200
