import asyncio
import io
import httpx
import pytest

from app.database import SessionLocal
from app.main import app
from app.models import (
    ActivityLog,
    ExtractedQuestion,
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
def setup_role_test_db():
    db = SessionLocal()
    try:
        db.query(ActivityLog).delete()
        db.query(ExtractedQuestion).delete()
        db.query(QuestionPaper).delete()
        db.query(User).delete()
        db.query(SchoolSharingPolicy).delete()
        db.query(School).delete()
        db.commit()

        s1 = School(school_name="School Alpha")
        s2 = School(school_name="School Beta")
        db.add_all([s1, s2])
        db.flush()
        db.add_all(
            [
                SchoolSharingPolicy(school_id=s1.id, sharing_enabled=False),
                SchoolSharingPolicy(school_id=s2.id, sharing_enabled=False),
            ]
        )

        users = [
            User(
                name="Platform Admin",
                email="padmin@roles.edu",
                password_hash=hash_password("Secret@123"),
                role="Platform Admin",
                school_id=None,
            ),
            User(
                name="School 1 Admin",
                email="s1admin@roles.edu",
                password_hash=hash_password("Secret@123"),
                role="School Admin",
                school_id=s1.id,
            ),
            User(
                name="School 1 Teacher",
                email="s1teacher@roles.edu",
                password_hash=hash_password("Secret@123"),
                role="Teacher",
                school_id=s1.id,
            ),
            User(
                name="School 1 HOD",
                email="s1hod@roles.edu",
                password_hash=hash_password("Secret@123"),
                role="HOD",
                school_id=s1.id,
            ),
            User(
                name="School 2 HOD",
                email="s2hod@roles.edu",
                password_hash=hash_password("Secret@123"),
                role="HOD",
                school_id=s2.id,
            ),
        ]
        db.add_all(users)
        db.commit()
        yield {"s1_id": s1.id, "s2_id": s2.id}
    finally:
        db.close()


def auth_headers(email: str) -> dict[str, str]:
    res = request(
        "POST",
        "/api/auth/login",
        json={"identifier": email, "password": "Secret@123"},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_platform_admin_permissions_and_school_limit():
    p_headers = auth_headers("padmin@roles.edu")

    ov = request("GET", "/api/platform/overview", headers=p_headers)
    assert ov.status_code == 200
    assert ov.json()["total_schools"] == 2
    assert ov.json()["max_schools"] == 3

    s3 = request("POST", "/api/schools", json={"school_name": "School Gamma"}, headers=p_headers)
    assert s3.status_code == 201
    s4 = request("POST", "/api/schools", json={"school_name": "School Delta"}, headers=p_headers)
    assert s4.status_code == 400

    sh = request(
        "PUT",
        f"/api/schools/{s3.json()['id']}/sharing",
        json={"sharing_enabled": True},
        headers=p_headers,
    )
    assert sh.status_code == 200
    assert sh.json()["sharing_enabled"] is True

    assert request("GET", "/api/school-admin/overview", headers=p_headers).status_code == 403
    assert request("GET", "/api/teacher/overview", headers=p_headers).status_code == 403
    assert request("GET", "/api/hod/overview", headers=p_headers).status_code == 403


def test_school_admin_permissions_and_isolation(setup_role_test_db):
    s1_id = setup_role_test_db["s1_id"]
    s2_id = setup_role_test_db["s2_id"]
    s1_admin = auth_headers("s1admin@roles.edu")

    ov = request("GET", "/api/school-admin/overview", headers=s1_admin)
    assert ov.status_code == 200
    assert ov.json()["school_name"] == "School Alpha"

    new_t = request(
        "POST",
        "/api/users",
        json={
            "name": "New School 1 Teacher",
            "email": "newt@roles.edu",
            "password": "Password@123",
            "role": "Teacher",
            "school_id": s1_id,
        },
        headers=s1_admin,
    )
    assert new_t.status_code == 201

    bad_role = request(
        "POST",
        "/api/users",
        json={
            "name": "Fake Platform Admin",
            "email": "fake@roles.edu",
            "password": "Password@123",
            "role": "Platform Admin",
        },
        headers=s1_admin,
    )
    assert bad_role.status_code == 403

    bad_school = request(
        "POST",
        "/api/users",
        json={
            "name": "Cross School Teacher",
            "email": "cross@roles.edu",
            "password": "Password@123",
            "role": "Teacher",
            "school_id": s2_id,
        },
        headers=s1_admin,
    )
    assert bad_school.status_code == 403

    logs = request("GET", "/api/activity-logs", headers=s1_admin)
    assert logs.status_code == 200
    assert all(item["school_id"] in (s1_id, None) for item in logs.json())
    assert request("GET", "/api/platform/overview", headers=s1_admin).status_code == 403
    assert request("GET", "/api/questions", headers=s1_admin).status_code == 403


def test_teacher_and_hod_workflows_and_role_isolation(setup_role_test_db):
    s1_id = setup_role_test_db["s1_id"]
    t_headers = auth_headers("s1teacher@roles.edu")
    h1_headers = auth_headers("s1hod@roles.edu")
    h2_headers = auth_headers("s2hod@roles.edu")

    hod_upload = request(
        "POST",
        "/api/papers/upload",
        data={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Mathematics",
            "academic_year": "2025-2026",
            "examination_type": "Quarterly",
            "school_id": str(s1_id),
        },
        files={"file": ("hod_blocked.pdf", io.BytesIO(VALID_PDF_BYTES), "application/pdf")},
        headers=h1_headers,
    )
    assert hod_upload.status_code == 403

    t_upload = request(
        "POST",
        "/api/papers/upload",
        data={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Mathematics",
            "academic_year": "2025-2026",
            "examination_type": "Quarterly",
            "school_id": str(s1_id),
            "auto_extract": "false",
        },
        files={"file": ("maths_term1.pdf", io.BytesIO(VALID_PDF_BYTES), "application/pdf")},
        headers=t_headers,
    )
    assert t_upload.status_code == 201, t_upload.text
    paper_id = t_upload.json()["id"]

    q_create = request(
        "POST",
        "/api/questions",
        json={
            "paper_id": paper_id,
            "question_number": "Q1",
            "question_text": "Solve x^2 - 5x + 6 = 0.",
            "marks": 2,
            "question_type": "Short Answer",
            "ai_suggested_chapter": "Algebra",
            "ai_suggested_topic": "Quadratic Equations",
            "ai_difficulty": "Medium",
        },
        headers=t_headers,
    )
    assert q_create.status_code == 201
    q_id = q_create.json()["id"]

    q_edit = request(
        "PUT",
        f"/api/questions/{q_id}",
        json={"question_text": "Solve the quadratic equation x^2 - 5x + 6 = 0."},
        headers=t_headers,
    )
    assert q_edit.status_code == 200

    assert request("POST", f"/api/questions/{q_id}/approve", json={}, headers=t_headers).status_code == 403
    assert request("GET", "/api/users", headers=t_headers).status_code == 403
    assert request("GET", "/api/activity-logs", headers=t_headers).status_code == 403

    assert (
        request("POST", f"/api/questions/{q_id}/approve", json={}, headers=h2_headers).status_code
        == 403
    )

    bad_reject = request("POST", f"/api/questions/{q_id}/reject", json={"comment": ""}, headers=h1_headers)
    assert bad_reject.status_code in (400, 422)

    ok_reject = request(
        "POST",
        f"/api/questions/{q_id}/reject",
        json={"comment": "Please mention factorization method."},
        headers=h1_headers,
    )
    assert ok_reject.status_code == 200
    assert ok_reject.json()["status"] == "Rejected"

    resubmit = request(
        "PUT",
        f"/api/questions/{q_id}",
        json={"question_text": "Solve x^2 - 5x + 6 = 0 by factorization."},
        headers=t_headers,
    )
    assert resubmit.status_code == 200
    assert resubmit.json()["status"] == "Pending Review"

    ok_approve = request(
        "POST",
        f"/api/questions/{q_id}/approve",
        json={"comment": "Verified."},
        headers=h1_headers,
    )
    assert ok_approve.status_code == 200
    assert ok_approve.json()["status"] == "Approved"

    bank_t = request("GET", "/api/questions/bank", headers=t_headers)
    assert bank_t.status_code == 200
    assert len(bank_t.json()) == 1

    hod_ov = request("GET", "/api/hod/overview", headers=h1_headers)
    assert hod_ov.status_code == 200
    assert hod_ov.json()["approved_questions"] == 1
    assert hod_ov.json()["approval_rate"] == 100.0
