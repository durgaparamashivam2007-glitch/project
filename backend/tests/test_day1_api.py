import asyncio
import io
import httpx
import pytest

from app.database import SessionLocal
from app.main import app
from app.models import QuestionPaper, School, SchoolSharingPolicy, User
from app.services.auth_service import hash_password

VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
VALID_JPG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01"


def request(method: str, url: str, **kwargs) -> httpx.Response:
    async def _send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as async_client:
            return await async_client.request(method, url, **kwargs)

    return asyncio.run(_send())


@pytest.fixture(scope="module", autouse=True)
def seed_day1_users():
    db = SessionLocal()
    try:
        db.query(QuestionPaper).delete()
        db.query(User).delete()
        db.query(SchoolSharingPolicy).delete()
        db.query(School).delete()
        db.commit()

        s1 = School(school_name="Test School One")
        s2 = School(school_name="Test School Two")
        db.add_all([s1, s2])
        db.flush()

        users = [
            User(
                name="Platform Admin",
                email="padmin@test.edu",
                password_hash=hash_password("Secret@123"),
                role="Platform Admin",
                school_id=None,
            ),
            User(
                name="School 1 Admin",
                email="s1admin@test.edu",
                password_hash=hash_password("Secret@123"),
                role="School Admin",
                school_id=s1.id,
            ),
            User(
                name="School 1 Teacher",
                email="s1teacher@test.edu",
                password_hash=hash_password("Secret@123"),
                role="Teacher",
                school_id=s1.id,
            ),
            User(
                name="School 1 HOD",
                email="s1hod@test.edu",
                password_hash=hash_password("Secret@123"),
                role="HOD",
                school_id=s1.id,
            ),
            User(
                name="School 2 Teacher",
                email="s2teacher@test.edu",
                password_hash=hash_password("Secret@123"),
                role="Teacher",
                school_id=s2.id,
            ),
        ]
        db.add_all(users)
        db.commit()
        yield {"s1_id": s1.id, "s2_id": s2.id}
    finally:
        db.close()


def login_as(email: str, password: str = "Secret@123") -> str:
    res = request("POST", "/api/auth/login", json={"identifier": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_health_endpoint():
    res = request("GET", "/api/health")
    assert res.status_code == 200
    assert res.json()["database"]["connected"] is True


def test_login_success_and_me():
    res = request(
        "POST",
        "/api/auth/login",
        json={"identifier": "s1teacher@test.edu", "password": "Secret@123"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["user"]["role"] == "Teacher"

    me_res = request(
        "GET",
        "/api/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "s1teacher@test.edu"


def test_invalid_login_rejected():
    res = request(
        "POST",
        "/api/auth/login",
        json={"identifier": "s1teacher@test.edu", "password": "WrongPassword"},
    )
    assert res.status_code == 401

    unauth = request("GET", "/api/auth/me")
    assert unauth.status_code == 401


def test_valid_uploads_pdf_jpg_png(seed_day1_users):
    token = login_as("s1teacher@test.edu")
    headers = {"Authorization": f"Bearer {token}"}
    base_form = {
        "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
        "class_name": "Class 10",
        "medium": "English",
        "subject": "Mathematics",
        "academic_year": "2025-2026",
        "examination_type": "Quarterly",
        "school_id": str(seed_day1_users["s1_id"]),
        "auto_extract": "false",
    }

    for fname, content, mime, expected_type in [
        ("maths_q1.pdf", VALID_PDF_BYTES, "application/pdf", "PDF"),
        ("science_q1.jpg", VALID_JPG_BYTES, "image/jpeg", "JPG"),
        ("english_q1.png", VALID_PNG_BYTES, "image/png", "PNG"),
    ]:
        res = request(
            "POST",
            "/api/papers/upload",
            data=base_form,
            files={"file": (fname, io.BytesIO(content), mime)},
            headers=headers,
        )
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["status"] == "Uploaded"
        assert body["file_type"] == expected_type
        assert body["original_filename"] == fname


def test_reject_unsupported_mismatch_oversize_and_traversal(seed_day1_users):
    token = login_as("s1teacher@test.edu")
    headers = {"Authorization": f"Bearer {token}"}
    base_form = {
        "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
        "class_name": "Class 12",
        "medium": "English",
        "subject": "Science",
        "academic_year": "2025-2026",
        "examination_type": "Half Yearly",
        "school_id": str(seed_day1_users["s1_id"]),
        "auto_extract": "false",
    }

    r1 = request(
        "POST",
        "/api/papers/upload",
        data=base_form,
        files={"file": ("notes.txt", io.BytesIO(b"hello text"), "text/plain")},
        headers=headers,
    )
    assert r1.status_code == 400

    r2 = request(
        "POST",
        "/api/papers/upload",
        data=base_form,
        files={"file": ("fake.pdf", io.BytesIO(VALID_PNG_BYTES), "application/pdf")},
        headers=headers,
    )
    assert r2.status_code == 400
    assert "mismatch" in r2.json()["detail"].lower()

    r3 = request(
        "POST",
        "/api/papers/upload",
        data=base_form,
        files={"file": ("../../evil.pdf", io.BytesIO(VALID_PDF_BYTES), "application/pdf")},
        headers=headers,
    )
    assert r3.status_code == 400
    assert "traversal" in r3.json()["detail"].lower()

    oversized = b"%PDF-1.4\n" + (b"A" * (20 * 1024 * 1024 + 100))
    r4 = request(
        "POST",
        "/api/papers/upload",
        data=base_form,
        files={"file": ("huge.pdf", io.BytesIO(oversized), "application/pdf")},
        headers=headers,
    )
    assert r4.status_code == 413


def test_list_search_filter_download_and_school_isolation():
    s1_token = login_as("s1teacher@test.edu")
    s2_token = login_as("s2teacher@test.edu")
    padmin_token = login_as("padmin@test.edu")

    res1 = request("GET", "/api/papers", headers={"Authorization": f"Bearer {s1_token}"})
    assert res1.status_code == 200
    assert res1.json()["total"] == 3
    assert res1.json()["stats"]["total_uploaded"] == 3
    paper_id = res1.json()["items"][0]["id"]

    search_res = request(
        "GET",
        "/api/papers",
        params={"search": "maths_q1", "class_name": "Class 10"},
        headers={"Authorization": f"Bearer {s1_token}"},
    )
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1

    dl_ok = request(
        "GET",
        f"/api/papers/{paper_id}/download",
        headers={"Authorization": f"Bearer {s1_token}"},
    )
    assert dl_ok.status_code == 200

    res2 = request("GET", "/api/papers", headers={"Authorization": f"Bearer {s2_token}"})
    assert res2.status_code == 200
    assert res2.json()["total"] == 0

    forbidden_detail = request(
        "GET",
        f"/api/papers/{paper_id}",
        headers={"Authorization": f"Bearer {s2_token}"},
    )
    assert forbidden_detail.status_code == 403

    forbidden_dl = request(
        "GET",
        f"/api/papers/{paper_id}/download",
        headers={"Authorization": f"Bearer {s2_token}"},
    )
    assert forbidden_dl.status_code == 403

    res_admin = request(
        "GET", "/api/papers", headers={"Authorization": f"Bearer {padmin_token}"}
    )
    assert res_admin.status_code == 200
    assert res_admin.json()["total"] == 3
