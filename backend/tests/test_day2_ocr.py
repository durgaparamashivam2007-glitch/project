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


def request(method: str, url: str, **kwargs) -> httpx.Response:
    async def _send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as async_client:
            return await async_client.request(method, url, **kwargs)

    return asyncio.run(_send())


def build_digital_sample_pdf_bytes() -> bytes:
    """Create a genuine 2-page Tamil Nadu State Board style digital PDF using PyMuPDF."""
    import pymupdf as fitz

    doc = fitz.open()

    # Page 1: Part I MCQs and Part II Short Answers
    p1 = doc.new_page(width=595, height=842)
    page1_lines = [
        "TAMIL NADU STATE BOARD (SAMACHEER KALVI) - CLASS 10 MATHEMATICS",
        "Time: 3 Hours                                      Max Marks: 100",
        "PART - I (1 Mark)",
        "1. What is the value of sin(30)?",
        "(a) 1/2 (b) 1/3 (c) 1 (d) 0",
        "2. If f(x) = 2x + 3, find f(2).",
        "(a) 5 (b) 7 (c) 9 (d) 11",
        "PART - II (2 Marks)",
        "3. Solve x^2 - 5x + 6 = 0. [2 Marks]",
        "4. Find the HCF of 12 and 18. (2 Marks)",
    ]
    y = 60
    for line in page1_lines:
        p1.insert_text((50, y), line, fontsize=11)
        y += 28

    # Page 2: Subquestions and 5-Mark OR Alternative
    p2 = doc.new_page(width=595, height=842)
    page2_lines = [
        "PART - III (5 Marks)",
        "5. Answer the following subquestions: [5 Marks]",
        "(i) Define a quadratic equation.",
        "(ii) Find the discriminant of x^2 + 4x + 4 = 0.",
        "6. Prove the Pythagoras theorem for a right-angled triangle. [5 Marks]",
        "OR",
        "Construct a triangle ABC with base 6 cm and height 4 cm.",
    ]
    y = 60
    for line in page2_lines:
        p2.insert_text((50, y), line, fontsize=11)
        y += 30

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def build_scanned_pdf_and_png_bytes() -> tuple[bytes, bytes]:
    """
    Create a REAL scanned question paper PNG and a PDF containing ONLY that raster image
    (zero selectable text) so PaddleOCR / RapidOCR ONNX is exercised end-to-end.
    """
    import pymupdf as fitz
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1200, 700), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    try:
        font = ImageFont.truetype("arial.ttf", 30)
        small_font = ImageFont.truetype("arial.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
        small_font = ImageFont.load_default()

    lines = [
        ("CLASS 10 SCIENCE - QUARTERLY EXAM", font),
        ("PART - I", font),
        ("1. What is the SI unit of force? (1 Mark)", small_font),
        ("(a) Joule   (b) Newton   (c) Watt   (d) Pascal", small_font),
        ("2. State Ohm's law. [2 Marks]", small_font),
    ]
    y = 50
    for text, f in lines:
        draw.text((60, y), text, fill=(0, 0, 0), font=f)
        y += 85

    png_buf = io.BytesIO()
    img.save(png_buf, format="PNG")
    png_bytes = png_buf.getvalue()

    pdf_doc = fitz.open()
    page = pdf_doc.new_page(width=600, height=350)
    page.insert_image(page.rect, stream=png_bytes)
    scanned_pdf_bytes = pdf_doc.tobytes()
    pdf_doc.close()
    return scanned_pdf_bytes, png_bytes


def build_blank_png_bytes() -> bytes:
    from PIL import Image

    img = Image.new("RGB", (400, 300), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="module", autouse=True)
def seed_day2_ocr_db():
    db = SessionLocal()
    try:
        db.query(ActivityLog).delete()
        db.query(ExtractedQuestion).delete()
        db.query(QuestionPaper).delete()
        db.query(User).delete()
        db.query(SchoolSharingPolicy).delete()
        db.query(School).delete()
        db.commit()

        s1 = School(school_name="OCR Test School")
        db.add(s1)
        db.flush()
        db.add(SchoolSharingPolicy(school_id=s1.id, sharing_enabled=False))

        users = [
            User(
                name="Day2 Platform Admin",
                email="padmin@day2.edu",
                password_hash=hash_password("Secret@123"),
                role="Platform Admin",
                school_id=None,
            ),
            User(
                name="Day2 School Admin",
                email="sadmin@day2.edu",
                password_hash=hash_password("Secret@123"),
                role="School Admin",
                school_id=s1.id,
            ),
            User(
                name="Day2 Teacher",
                email="teacher@day2.edu",
                password_hash=hash_password("Secret@123"),
                role="Teacher",
                school_id=s1.id,
            ),
            User(
                name="Day2 HOD",
                email="hod@day2.edu",
                password_hash=hash_password("Secret@123"),
                role="HOD",
                school_id=s1.id,
            ),
        ]
        db.add_all(users)
        db.commit()
        yield {"school_id": s1.id}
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


def test_only_teachers_can_upload(seed_day2_ocr_db):
    sid = str(seed_day2_ocr_db["school_id"])
    pdf_bytes = build_digital_sample_pdf_bytes()
    form = {
        "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
        "class_name": "Class 10",
        "medium": "English",
        "subject": "Mathematics",
        "academic_year": "2025-2026",
        "examination_type": "Quarterly",
        "school_id": sid,
        "auto_extract": "false",
    }

    for blocked_email in ["padmin@day2.edu", "sadmin@day2.edu", "hod@day2.edu"]:
        r = request(
            "POST",
            "/api/papers/upload",
            data=form,
            files={"file": ("sample.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            headers=login_headers(blocked_email),
        )
        assert r.status_code == 403, f"Expected 403 for {blocked_email}, got {r.status_code}"


def test_digital_pdf_extraction_structure_and_bank_isolation(seed_day2_ocr_db):
    sid = str(seed_day2_ocr_db["school_id"])
    t_headers = login_headers("teacher@day2.edu")
    h_headers = login_headers("hod@day2.edu")
    pdf_bytes = build_digital_sample_pdf_bytes()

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
            "school_id": sid,
            "auto_extract": "false",
        },
        files={"file": ("maths_digital_sample.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        headers=t_headers,
    )
    assert up.status_code == 201, up.text
    paper_id = up.json()["id"]
    assert up.json()["status"] == "Uploaded"

    ext = request("POST", f"/api/papers/{paper_id}/extract", headers=t_headers)
    assert ext.status_code == 200, ext.text
    payload = ext.json()

    assert payload["paper"]["pdf_type"] == "digital"
    assert payload["paper"]["page_count"] == 2
    assert payload["paper"]["ocr_engine"] == "PyMuPDF"
    assert payload["paper"]["status"] == "In review"
    assert payload["paper"]["extraction_status"] == "Completed"
    assert payload["total_questions"] == 6
    assert payload["mcq_count"] >= 2
    assert payload["or_count"] == 1

    qs = payload["questions"]
    # Order & page references preserved
    assert [q["order_index"] for q in qs] == [1, 2, 3, 4, 5, 6]
    assert qs[0]["page_number"] == 1
    assert qs[4]["page_number"] == 2
    assert qs[5]["page_number"] == 2

    # MCQ options parsed
    assert len(qs[0]["options"]) == 4
    assert qs[0]["question_type"] == "MCQ"

    # Math expression detected
    assert len(qs[2]["math_expressions"]) >= 1
    assert qs[2]["marks"] == 2

    # Subquestions parsed
    assert len(qs[4]["subquestions"]) == 2
    assert qs[4]["marks"] == 5

    # OR alternative parsed
    assert qs[5]["has_or_alternative"] is True
    assert "Construct a triangle" in (qs[5]["or_alternative_text"] or "")

    # Unapproved extracted questions must NEVER appear in Approved Question Bank
    bank = request("GET", "/api/questions/bank", headers=t_headers)
    assert bank.status_code == 200
    assert len(bank.json()) == 0

    # Approve 1 question as HOD -> only that 1 appears in Question Bank
    app_res = request(
        "POST",
        f"/api/questions/{qs[0]['id']}/approve",
        json={"comment": "Verified."},
        headers=h_headers,
    )
    assert app_res.status_code == 200
    bank_after = request("GET", "/api/questions/bank", headers=h_headers)
    assert len(bank_after.json()) == 1
    assert bank_after.json()[0]["id"] == qs[0]["id"]


def test_scanned_pdf_and_png_ocr_and_blank_error_handling(seed_day2_ocr_db):
    sid = str(seed_day2_ocr_db["school_id"])
    t_headers = login_headers("teacher@day2.edu")
    scanned_pdf_bytes, png_bytes = build_scanned_pdf_and_png_bytes()

    # 1. Scanned PDF (zero selectable text)
    up_scan = request(
        "POST",
        "/api/papers/upload",
        data={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Science",
            "academic_year": "2025-2026",
            "examination_type": "Quarterly",
            "school_id": sid,
            "auto_extract": "false",
        },
        files={"file": ("science_scanned.pdf", io.BytesIO(scanned_pdf_bytes), "application/pdf")},
        headers=t_headers,
    )
    assert up_scan.status_code == 201, up_scan.text
    scan_res = request("POST", f"/api/papers/{up_scan.json()['id']}/extract", headers=t_headers)
    assert scan_res.status_code == 200, scan_res.text
    scan_body = scan_res.json()
    assert scan_body["paper"]["pdf_type"] == "scanned"
    assert "PaddleOCR" in scan_body["paper"]["ocr_engine"]
    assert scan_body["total_questions"] >= 1
    assert scan_body["paper"]["status"] == "In review"

    # 2. Raw PNG image
    up_img = request(
        "POST",
        "/api/papers/upload",
        data={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Science",
            "academic_year": "2025-2026",
            "examination_type": "Quarterly",
            "school_id": sid,
            "auto_extract": "false",
        },
        files={"file": ("science_scan.png", io.BytesIO(png_bytes), "image/png")},
        headers=t_headers,
    )
    assert up_img.status_code == 201, up_img.text
    img_res = request("POST", f"/api/papers/{up_img.json()['id']}/extract", headers=t_headers)
    assert img_res.status_code == 200, img_res.text
    assert img_res.json()["paper"]["pdf_type"] == "image"
    assert img_res.json()["total_questions"] >= 1

    # 3. Blank/unreadable PNG handled gracefully
    up_blank = request(
        "POST",
        "/api/papers/upload",
        data={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Science",
            "academic_year": "2025-2026",
            "examination_type": "Quarterly",
            "school_id": sid,
            "auto_extract": "false",
        },
        files={"file": ("blank.png", io.BytesIO(build_blank_png_bytes()), "image/png")},
        headers=t_headers,
    )
    assert up_blank.status_code == 201
    blank_res = request("POST", f"/api/papers/{up_blank.json()['id']}/extract", headers=t_headers)
    assert blank_res.status_code == 200
    assert blank_res.json()["paper"]["extraction_status"] == "Failed"
    assert blank_res.json()["paper"]["extraction_error"]
    assert blank_res.json()["paper"]["status"] == "Uploaded"
