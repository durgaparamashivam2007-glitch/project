import asyncio
import io
import httpx
import pytest
import pymupdf as fitz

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


def request(method: str, url: str, **kwargs) -> httpx.Response:
    async def _send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as async_client:
            return await async_client.request(method, url, **kwargs)

    return asyncio.run(_send())


def build_pdf_paper(lines_by_page: list[list[str]]) -> bytes:
    doc = fitz.open()
    for page_lines in lines_by_page:
        page = doc.new_page(width=595, height=842)
        y = 60
        for line in page_lines:
            page.insert_text((50, y), line, fontsize=11)
            y += 28
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture(scope="module", autouse=True)
def seed_day3_db():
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

        s1 = School(school_name="Day3 School One")
        s2 = School(school_name="Day3 School Two")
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
                    name="Day3 Platform Admin",
                    email="padmin@day3.edu",
                    password_hash=hash_password("Secret@123"),
                    role="Platform Admin",
                    school_id=None,
                ),
                User(
                    name="Day3 School1 Admin",
                    email="s1admin@day3.edu",
                    password_hash=hash_password("Secret@123"),
                    role="School Admin",
                    school_id=s1.id,
                ),
                User(
                    name="Day3 School1 Teacher",
                    email="s1teacher@day3.edu",
                    password_hash=hash_password("Secret@123"),
                    role="Teacher",
                    school_id=s1.id,
                ),
                User(
                    name="Day3 School1 HOD",
                    email="s1hod@day3.edu",
                    password_hash=hash_password("Secret@123"),
                    role="HOD",
                    school_id=s1.id,
                ),
                User(
                    name="Day3 School2 HOD",
                    email="s2hod@day3.edu",
                    password_hash=hash_password("Secret@123"),
                    role="HOD",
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


def test_complete_day3_workflow_and_duplicate_detection(seed_day3_db):
    s1_id = str(seed_day3_db["s1_id"])
    t_headers = login_headers("s1teacher@day3.edu")
    h1_headers = login_headers("s1hod@day3.edu")
    h2_headers = login_headers("s2hod@day3.edu")
    sa_headers = login_headers("s1admin@day3.edu")
    pa_headers = login_headers("padmin@day3.edu")

    # 1. Teacher uploads real 2-page PDF
    pdf1 = build_pdf_paper(
        [
            [
                "TAMIL NADU STATE BOARD (SAMACHEER KALVI) - CLASS 10 MATHEMATICS",
                "PART - II (2 Marks)",
                "1. Solve the quadratic equation x^2 - 5x + 6 = 0. [2 Marks]",
                "2. Find the distance between the points (1, 2) and (4, 6). [2 Marks]",
            ],
            [
                "PART - III (5 Marks)",
                "3. Prove the basic proportionality theorem. State its converse. [5 Marks]",
            ],
        ]
    )
    up1 = request(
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
        files={"file": ("maths_p1.pdf", io.BytesIO(pdf1), "application/pdf")},
        headers=t_headers,
    )
    assert up1.status_code == 201
    p1_id = up1.json()["id"]

    # 2. OCR extracts questions
    ext1 = request("POST", f"/api/papers/{p1_id}/extract", headers=t_headers)
    assert ext1.status_code == 200
    qs = ext1.json()["questions"]
    assert len(qs) == 3

    # Verify original page image endpoint returns valid PNG bytes and blocks cross-school
    img_res = request("GET", f"/api/papers/{p1_id}/pages/2/image", headers=t_headers)
    assert img_res.status_code == 200
    assert img_res.content.startswith(b"\x89PNG\r\n\x1a\n")
    assert request("GET", f"/api/papers/{p1_id}/pages/1/image", headers=h2_headers).status_code == 403

    # 3. Teacher edits Q1 and saves corrections (stays Pending Review)
    edit_res = request(
        "PUT",
        f"/api/questions/{qs[0]['id']}",
        json={
            "question_number": "Q1",
            "question_text": "Solve the quadratic equation x^2 - 5x + 6 = 0 by factorization.",
            "marks": 3,
            "question_type": "Short Answer",
            "ai_suggested_chapter": "Algebra",
            "ai_suggested_topic": "Quadratic Equations",
            "ai_difficulty": "Medium",
            "teacher_notes": "Verified against page 1.",
        },
        headers=t_headers,
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["status"] == "Pending Review"
    assert edit_res.json()["marks"] == 3

    # 4. Teacher splits Q3 into two questions (3a, 3b)
    split_res = request(
        "POST",
        f"/api/questions/{qs[2]['id']}/split",
        json={
            "first_question_number": "Q3a",
            "first_text": "Prove the basic proportionality theorem.",
            "first_marks": 3,
            "second_question_number": "Q3b",
            "second_text": "State the converse of basic proportionality theorem.",
            "second_marks": 2,
        },
        headers=t_headers,
    )
    assert split_res.status_code == 200
    split_pair = split_res.json()
    assert len(split_pair) == 2

    # 5. Teacher merges Q3a & Q3b back into Q3
    merge_res = request(
        "POST",
        "/api/questions/merge",
        json={
            "primary_question_id": split_pair[0]["id"],
            "secondary_question_id": split_pair[1]["id"],
            "merged_question_number": "Q3",
            "merged_marks": 5,
        },
        headers=t_headers,
    )
    assert merge_res.status_code == 200
    assert merge_res.json()["marks"] == 5

    # 6. Teacher reorders questions (put Q2 first)
    all_qs = request("GET", "/api/questions", params={"paper_id": p1_id}, headers=t_headers).json()
    assert len(all_qs) == 3
    new_order = [all_qs[1]["id"], all_qs[0]["id"], all_qs[2]["id"]]
    reorder_res = request(
        "POST",
        f"/api/papers/{p1_id}/questions/reorder",
        json={"ordered_question_ids": new_order},
        headers=t_headers,
    )
    assert reorder_res.status_code == 200
    assert [q["id"] for q in reorder_res.json()] == new_order

    # 7. Teacher submits all reviewed questions to HOD
    sub_res = request("POST", f"/api/papers/{p1_id}/questions/submit", headers=t_headers)
    assert sub_res.status_code == 200
    assert sub_res.json()["submitted_count"] == 3

    # 8. School Admin & Platform Admin see activity logs
    assert request("GET", "/api/activity-logs", headers=sa_headers).status_code == 200
    assert request("GET", "/api/activity-logs", headers=pa_headers).status_code == 200

    # 9. Cross-school HOD blocked; School 1 HOD rejects one with comment and approves Q1
    submitted = request("GET", "/api/questions", params={"status": "Submitted"}, headers=h1_headers).json()
    assert len(submitted) == 3
    q1 = next(q for q in submitted if q["question_number"] == "Q1")
    q2 = next(q for q in submitted if q["question_number"] == "Q2")

    assert request("POST", f"/api/questions/{q1['id']}/approve", json={}, headers=h2_headers).status_code == 403

    rej = request(
        "POST",
        f"/api/questions/{q2['id']}/reject",
        json={"comment": "Clarify distance formula unit."},
        headers=h1_headers,
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "Rejected"
    assert rej.json()["reviewed_at"] is not None

    app_q1 = request(
        "POST",
        f"/api/questions/{q1['id']}/approve",
        json={"comment": "Verified accurate."},
        headers=h1_headers,
    )
    assert app_q1.status_code == 200
    assert app_q1.json()["status"] == "Approved"
    assert app_q1.json()["reviewed_by_name"] == "Day3 School1 HOD"

    # 10. Approved Question Bank returns ONLY approved Q1 and supports ALL 8 filters
    filters_meta = request("GET", "/api/questions/bank/filters", headers=t_headers)
    assert filters_meta.status_code == 200
    assert "Algebra" in filters_meta.json()["chapters"]

    bank_hit = request(
        "GET",
        "/api/questions/bank",
        params={
            "search": "factorization",
            "class_name": "Class 10",
            "subject": "Mathematics",
            "chapter": "Algebra",
            "topic": "Quadratic Equations",
            "marks": 3,
            "question_type": "Short Answer",
            "difficulty": "Medium",
            "academic_year": "2025-2026",
        },
        headers=t_headers,
    )
    assert bank_hit.status_code == 200
    assert len(bank_hit.json()) == 1
    assert bank_hit.json()[0]["id"] == q1["id"]
    assert bank_hit.json()[0]["paper_name"] == "maths_p1.pdf"

    # Wrong filter returns empty list
    bank_miss = request("GET", "/api/questions/bank", params={"difficulty": "Hard"}, headers=t_headers)
    assert bank_miss.status_code == 200
    assert len(bank_miss.json()) == 0

    # 11. Duplicate Detection across a second paper (Exact & Similar, non-destructive)
    pdf2 = build_pdf_paper(
        [
            [
                "TAMIL NADU STATE BOARD (SAMACHEER KALVI) - CLASS 10 MATHEMATICS",
                "PART - II (2 Marks)",
                "1. Solve the quadratic equation x^2 - 5x + 6 = 0 by factorization. [3 Marks]",
                "2. Find the distance between the points (2, 3) and (5, 7). [2 Marks]",
            ]
        ]
    )
    up2 = request(
        "POST",
        "/api/papers/upload",
        data={
            "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
            "class_name": "Class 10",
            "medium": "English",
            "subject": "Mathematics",
            "academic_year": "2026-2027",
            "examination_type": "Half Yearly",
            "school_id": s1_id,
            "auto_extract": "false",
        },
        files={"file": ("maths_p2.pdf", io.BytesIO(pdf2), "application/pdf")},
        headers=t_headers,
    )
    assert up2.status_code == 201
    p2_id = up2.json()["id"]
    assert request("POST", f"/api/papers/{p2_id}/extract", headers=t_headers).status_code == 200

    dups = request("GET", "/api/questions/duplicates", headers=t_headers)
    assert dups.status_code == 200
    pairs = dups.json()
    assert len(pairs) >= 2
    assert any(p["match_type"] == "Exact" for p in pairs)
    assert any(p["match_type"] == "Similar" for p in pairs)

    exact_pair = next(p for p in pairs if p["match_type"] == "Exact")
    cls_res = request(
        "POST",
        "/api/questions/duplicates/classify",
        json={
            "question_a_id": exact_pair["question_a"]["id"],
            "question_b_id": exact_pair["question_b"]["id"],
            "classification": "Same",
            "notes": "Identical question repeated in 2026-2027 paper.",
        },
        headers=h1_headers,
    )
    assert cls_res.status_code == 200
    assert cls_res.json()["classification"] == "Same"

    # Confirm NO questions were deleted or merged automatically
    total_q_after = request("GET", "/api/questions", headers=t_headers).json()
    assert len(total_q_after) == 5
