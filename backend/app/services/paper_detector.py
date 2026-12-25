import re
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session, selectinload

from app.config import (
    ALLOWED_ACADEMIC_YEARS,
    ALLOWED_EXAM_TYPES,
    BOARD_NAME,
    CLASS_10_SUBJECTS,
)
from app.models import SchoolGroup
from app.services.ai_question_generator import _call_llm_json, get_ai_provider_status


def _extract_preview_text(file_path: str, file_type: str, max_chars: int = 3500) -> str:
    path = Path(file_path)
    if not path.is_file():
        return ""
    try:
        if file_type == "PDF":
            import pymupdf as fitz

            doc = fitz.open(str(path))
            if doc.is_encrypted:
                doc.close()
                return ""
            parts: list[str] = []
            total = 0
            for page in doc:
                txt = page.get_text("text").strip()
                if len(re.sub(r"\s+", "", txt)) >= 30:
                    parts.append(txt)
                    total += len(txt)
                elif len(parts) == 0:
                    try:
                        from app.services.ocr_service import _run_image_ocr

                        pix = page.get_pixmap(dpi=150)
                        ocr_txt, _ = _run_image_ocr(pix.tobytes("png"))
                        if ocr_txt.strip():
                            parts.append(ocr_txt.strip())
                            total += len(ocr_txt)
                    except Exception:
                        pass
                if total >= max_chars:
                    break
            doc.close()
            return "\n".join(parts)[:max_chars]

        if file_type in {"JPG", "PNG"}:
            from app.services.ocr_service import _run_image_ocr

            txt, _ = _run_image_ocr(path.read_bytes())
            return txt[:max_chars]
    except Exception:
        return ""
    return ""


def _heuristic_detect(text: str, filename: str, school_groups: list[SchoolGroup]) -> dict:
    combined = f"{filename}\n{text}"
    low = combined.lower()

    # 1. Detect Class
    detected_class: Optional[str] = None
    c12_hit = bool(re.search(r"\b(class\s*[-–:]?\s*12|xii|std\.?\s*[-–:]?\s*12|plus\s*two|\+2|12th|hsc)\b", low))
    c10_hit = bool(re.search(r"\b(class\s*[-–:]?\s*10|sslc|std\.?\s*[-–:]?\s*10|10th|\bx\s+std\b)\b", low))
    if c12_hit and not c10_hit:
        detected_class = "Class 12"
    elif c10_hit and not c12_hit:
        detected_class = "Class 10"

    # 2. Detect Board, Medium, Year, Exam Type
    board = BOARD_NAME if any(k in low for k in ("tamil nadu", "samacheer", "dge", "sslc", "hsc", "state board")) else BOARD_NAME
    medium = "English"
    detected_year: Optional[str] = None
    yr_match = re.search(r"(202[3-7])\s*[-/–]\s*(202[4-8]|2[4-8])", combined)
    if yr_match:
        y1 = yr_match.group(1)
        y2 = yr_match.group(2)
        if len(y2) == 2:
            y2 = "20" + y2
        cand = f"{y1}-{y2}"
        if cand in ALLOWED_ACADEMIC_YEARS:
            detected_year = cand

    detected_exam: Optional[str] = None
    for ex in ALLOWED_EXAM_TYPES:
        key = ex.split("/")[0].strip().lower()
        if key in low:
            detected_exam = ex
            break
    if not detected_exam and "public" in low:
        detected_exam = "Annual / Public Exam"

    # 3. Detect Subject & Class 12 Group
    # Strip boilerplate phrases that cause false positives (e.g. "Tamil Nadu" -> "Tamil", "English Medium" -> "English")
    subj_low = re.sub(r"\btamil\s+nadu\b", " ", low)
    subj_low = re.sub(r"\benglish\s+medium\b", " ", subj_low)

    # Prefer explicit "Subject: <name>" header line when present
    subj_header_match = re.search(r"subject\s*[:\-]\s*([^\n\r]+)", subj_low)
    subj_header = subj_header_match.group(1).strip() if subj_header_match else ""

    detected_subject: Optional[str] = None
    detected_group_id: Optional[int] = None
    detected_group_name: Optional[str] = None
    detected_subject_id: Optional[int] = None

    def _match_c10_subject(haystack: str) -> Optional[str]:
        # Check longer / more specific names first (e.g. Social Science before Science)
        for s in sorted(CLASS_10_SUBJECTS, key=len, reverse=True):
            if re.search(rf"\b{re.escape(s.lower())}\b", haystack):
                return s
        if re.search(r"\bmaths?\b", haystack):
            return "Mathematics"
        return None

    if detected_class == "Class 10":
        detected_subject = (
            (_match_c10_subject(subj_header) if subj_header else None)
            or _match_c10_subject(subj_low)
        )
    else:
        # Check school's active Class 12 group subjects (prefer explicit Subject: header)
        best_group = None
        best_subj = None
        best_score = -1
        for g in school_groups:
            if not g.is_active:
                continue
            g_hit = g.group_name.lower() in low or g.group_code.lower() in low
            for s in g.subjects:
                if not s.is_active:
                    continue
                pat = rf"\b{re.escape(s.subject_name.lower())}\b"
                in_header = bool(subj_header and re.search(pat, subj_header))
                in_body = bool(re.search(pat, subj_low))
                if not (in_header or in_body):
                    continue
                score = (4 if in_header else 1) + (2 if g_hit else 0)
                if score > best_score:
                    best_score = score
                    best_group = g
                    best_subj = s
        if best_subj is not None:
            detected_class = detected_class or "Class 12"
            detected_group_id = best_group.id
            detected_group_name = best_group.group_name
            detected_subject_id = best_subj.id
            detected_subject = best_subj.subject_name
        elif detected_class is None:
            detected_subject = (
                (_match_c10_subject(subj_header) if subj_header else None)
                or _match_c10_subject(subj_low)
            )

    filled_count = sum(1 for x in [detected_class, detected_subject] if x)
    if detected_class == "Class 12" and not detected_group_id:
        filled_count -= 0.5
    confidence = "high" if filled_count >= 2 else ("medium" if filled_count >= 1 else "low")

    return {
        "class_name": detected_class,
        "subject": detected_subject,
        "group_id": detected_group_id,
        "group_name": detected_group_name,
        "subject_id": detected_subject_id,
        "board_name": board,
        "medium": medium,
        "academic_year": detected_year,
        "examination_type": detected_exam,
        "confidence": confidence,
        "uncertain": confidence != "high",
        "detection_source": "OCR + Heuristic",
        "text_preview": text[:400],
    }


def detect_paper_metadata(
    db: Session,
    school_id: int,
    file_path: str,
    file_type: str,
    filename: str,
) -> dict:
    """
    Analyze an uploaded previous question paper via OCR/PyMuPDF and optional Gemini AI
    to suggest Class, Subject, Class 12 Group, Board, Medium, Academic Year, and Exam Type.
    Always marks uncertain detections so the teacher confirms manually before saving.
    """
    groups = (
        db.query(SchoolGroup)
        .options(selectinload(SchoolGroup.subjects))
        .filter(SchoolGroup.school_id == school_id, SchoolGroup.is_active.is_(True))
        .all()
    )
    text = _extract_preview_text(file_path, file_type)
    result = _heuristic_detect(text, filename, groups)

    # Optionally refine with Gemini AI if configured and text is available
    ai_info = get_ai_provider_status()
    if ai_info["configured"] and len(text.strip()) >= 40:
        try:
            groups_summary = [
                {
                    "group_id": g.id,
                    "group_name": g.group_name,
                    "group_code": g.group_code,
                    "subjects": [
                        {"subject_id": s.id, "subject_name": s.subject_name}
                        for s in g.subjects
                        if s.is_active
                    ],
                }
                for g in groups
            ]
            prompt = (
                f"Filename: {filename}\n"
                f"Document text excerpt:\n{text[:2500]}\n\n"
                f"Allowed Class 10 subjects: {CLASS_10_SUBJECTS}\n"
                f"School's active Class 12 groups & subjects: {groups_summary}\n"
                f"Allowed academic years: {ALLOWED_ACADEMIC_YEARS}\n"
                f"Allowed exam types: {ALLOWED_EXAM_TYPES}\n\n"
                "Identify metadata carefully. If uncertain, return null for that field.\n"
                'Return JSON: {"class_name": "Class 10"|"Class 12"|null, "subject": string|null, '
                '"group_id": int|null, "subject_id": int|null, "academic_year": string|null, '
                '"examination_type": string|null, "confidence": "high"|"medium"|"low", "note": string}'
            )
            parsed, prov = _call_llm_json(
                "You analyze Indian Tamil Nadu State Board question papers and extract exact metadata. Return ONLY valid JSON.",
                prompt,
            )
            if parsed.get("class_name") in {"Class 10", "Class 12"}:
                result["class_name"] = parsed["class_name"]
            if parsed.get("subject"):
                result["subject"] = str(parsed["subject"])
            if parsed.get("academic_year") in ALLOWED_ACADEMIC_YEARS:
                result["academic_year"] = parsed["academic_year"]
            if parsed.get("examination_type") in ALLOWED_EXAM_TYPES:
                result["examination_type"] = parsed["examination_type"]

            if result["class_name"] == "Class 12" and parsed.get("group_id"):
                matched_g = next((g for g in groups if g.id == parsed["group_id"]), None)
                if matched_g:
                    result["group_id"] = matched_g.id
                    result["group_name"] = matched_g.group_name
                    matched_s = next(
                        (s for s in matched_g.subjects if s.id == parsed.get("subject_id") and s.is_active),
                        None,
                    )
                    if matched_s:
                        result["subject_id"] = matched_s.id
                        result["subject"] = matched_s.subject_name
            elif result["class_name"] == "Class 10":
                result["group_id"] = None
                result["group_name"] = None
                result["subject_id"] = None

            conf = str(parsed.get("confidence") or result["confidence"]).lower()
            if conf in {"high", "medium", "low"}:
                result["confidence"] = conf
                result["uncertain"] = conf != "high" or not result["class_name"] or not result["subject"]
            result["detection_source"] = f"OCR + AI ({prov})"
            if parsed.get("note"):
                result["note"] = str(parsed["note"])
        except Exception:
            # Keep heuristic detection gracefully if AI refinement fails
            pass

    if not result.get("class_name") or not result.get("subject"):
        result["uncertain"] = True
        result["confidence"] = "low"
        result.setdefault("note", "Could not detect Class or Subject with high certainty. Please confirm manually.")
    elif result["class_name"] == "Class 12" and not result.get("group_id"):
        result["uncertain"] = True
        result.setdefault("note", "Class 12 detected — please confirm the exact Academic Group and Subject.")

    return result
