import json
import os
import re
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile, status

from app.config import DEFAULT_SYLLABUS_MAX_FILE_SIZE_MB, SYLLABUS_UPLOAD_DIR
from app.services.file_validation import detect_actual_file_type

SYLLABUS_EXT_MAP = {
    ".pdf": ("PDF", "pdf", "application/pdf"),
    ".docx": (
        "DOCX",
        "docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ),
    ".jpg": ("JPG", "jpg", "image/jpeg"),
    ".jpeg": ("JPG", "jpg", "image/jpeg"),
    ".png": ("PNG", "png", "image/png"),
}

UNIT_RE = re.compile(
    r"^\s*(?:UNIT|MODULE|PART)\s*[-–—:]?\s*([IVXLC0-9]+)\s*[-–—:.]?\s*(.*)$",
    re.IGNORECASE,
)
CHAPTER_RE = re.compile(
    r"^\s*(?:CHAPTER|LESSON|CH\.?)\s*[-–—:]?\s*([0-9]+(?:\.[0-9]+)?)\s*[-–—:.]?\s*(.*)$",
    re.IGNORECASE,
)
NUMBERED_CHAPTER_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*[\.\):\-]\s+(.{3,160})$")
TOPIC_BULLET_RE = re.compile(r"^\s*(?:[-•*–·]|\([a-z0-9]+\)|[a-z]\))\s+(.{2,220})$", re.IGNORECASE)


@dataclass
class ValidatedSyllabusFile:
    stored_filename: str
    original_filename: str
    file_type: str
    file_size: int
    file_path: str
    media_type: str


@dataclass
class ParsedChapter:
    chapter_number: str
    chapter_name: str
    topics: list[str] = field(default_factory=list)


@dataclass
class ParsedUnit:
    unit_number: str
    unit_name: str
    chapters: list[ParsedChapter] = field(default_factory=list)


@dataclass
class SyllabusExtractionOutput:
    status: str  # Completed | Partial | Failed
    raw_text: str
    units: list[ParsedUnit]
    error: Optional[str] = None


def _is_valid_docx(file_path: Path) -> bool:
    """Verify DOCX is a valid ZIP container with Word XML entry."""
    try:
        if not zipfile.is_zipfile(file_path):
            return False
        with zipfile.ZipFile(file_path, "r") as zf:
            names = set(zf.namelist())
            return "word/document.xml" in names and "[Content_Types].xml" in names
    except Exception:
        return False


def _sanitize_syllabus_filename(raw_filename: Optional[str]) -> tuple[str, str]:
    if not raw_filename or not raw_filename.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded syllabus file must have a valid filename.",
        )
    if "\x00" in raw_filename:
        raise HTTPException(status_code=400, detail="Unsafe filename rejected.")
    normalized = raw_filename.replace("\\", "/")
    if ".." in normalized.split("/") or normalized.startswith("/"):
        raise HTTPException(status_code=400, detail="Path traversal sequence rejected.")
    basename = os.path.basename(normalized).strip()
    stem, ext = os.path.splitext(basename)
    ext_lower = ext.lower()
    if ext_lower not in SYLLABUS_EXT_MAP:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported syllabus format. Allowed formats: PDF, DOCX, JPG, PNG.",
        )
    safe_stem = re.sub(r"[^A-Za-z0-9._ -]+", "_", stem).strip(" ._") or "syllabus"
    return f"{safe_stem[:180]}{ext_lower}", ext_lower


async def validate_and_save_syllabus_file(
    upload: UploadFile,
    max_size_mb: Optional[int] = None,
) -> ValidatedSyllabusFile:
    limit_mb = int(max_size_mb) if max_size_mb is not None else DEFAULT_SYLLABUS_MAX_FILE_SIZE_MB
    limit_bytes = limit_mb * 1024 * 1024
    safe_name, ext_lower = _sanitize_syllabus_filename(upload.filename)
    expected_type, canonical_ext, media_type = SYLLABUS_EXT_MAP[ext_lower]

    SYLLABUS_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid.uuid4().hex}.{canonical_ext}"
    target_path = (SYLLABUS_UPLOAD_DIR / stored_filename).resolve()
    if SYLLABUS_UPLOAD_DIR not in target_path.parents:
        raise HTTPException(status_code=400, detail="Invalid storage destination.")

    total_bytes = 0
    header = bytearray()
    try:
        with open(target_path, "wb") as out:
            while True:
                chunk = await upload.read(64 * 1024)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > limit_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail=(
                            f"Syllabus file exceeds the currently allowed maximum upload size "
                            f"of {limit_mb} MB. Contact the System Administrator if a larger limit is needed."
                        ),
                    )
                if len(header) < 16:
                    header.extend(chunk[: 16 - len(header)])
                out.write(chunk)

        if total_bytes == 0:
            raise HTTPException(status_code=400, detail="Uploaded syllabus file is empty.")

        if expected_type == "DOCX":
            if not _is_valid_docx(target_path):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid DOCX file content. Please upload a valid Microsoft Word (.docx) document.",
                )
        else:
            actual_type = detect_actual_file_type(bytes(header))
            if actual_type is None:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid syllabus file signature. Only genuine PDF, DOCX, JPG, or PNG files are allowed.",
                )
            if actual_type != expected_type:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"File extension mismatch: '{safe_name}' ends with '{ext_lower}', "
                        f"but its actual content is {actual_type}."
                    ),
                )

        return ValidatedSyllabusFile(
            stored_filename=stored_filename,
            original_filename=safe_name,
            file_type=expected_type,
            file_size=total_bytes,
            file_path=str(target_path),
            media_type=media_type,
        )
    except HTTPException:
        if target_path.exists():
            target_path.unlink(missing_ok=True)
        raise
    except Exception as exc:
        if target_path.exists():
            target_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to store syllabus file: {exc}",
        ) from exc
    finally:
        await upload.close()


def remove_syllabus_file(file_path: str) -> None:
    try:
        path = Path(file_path).resolve()
        if SYLLABUS_UPLOAD_DIR in path.parents and path.exists():
            path.unlink()
    except OSError:
        pass


def extract_text_from_syllabus(file_path: str, file_type: str) -> tuple[str, Optional[str]]:
    """Extract raw text from PDF, DOCX, JPG, or PNG. Returns (text, error_or_none)."""
    path = Path(file_path)
    if not path.is_file():
        return "", "Uploaded syllabus file could not be found on disk."

    try:
        if file_type == "DOCX":
            from docx import Document

            doc = Document(str(path))
            parts: list[str] = []
            for p in doc.paragraphs:
                txt = p.text.strip()
                if txt:
                    parts.append(txt)
            for table in doc.tables:
                for row in table.rows:
                    row_txt = " | ".join(c.text.strip().replace("\n", " ") for c in row.cells if c.text.strip())
                    if row_txt:
                        parts.append(row_txt)
            return "\n".join(parts), None

        if file_type == "PDF":
            import pymupdf as fitz

            doc = fitz.open(str(path))
            if doc.is_encrypted:
                doc.close()
                return "", "PDF is password-protected/encrypted. Please upload an unlocked syllabus."

            total_pages = len(doc)
            ocr_dpi = 150 if total_pages > 20 else 180
            page_texts: list[str] = []
            for page in doc:
                txt = page.get_text("text").strip()
                if len(re.sub(r"\s+", "", txt)) >= 30:
                    page_texts.append(txt)
                else:
                    # OCR fallback for scanned syllabus pages (release pixmap promptly for large PDFs)
                    pix = None
                    try:
                        from app.services.ocr_service import _run_image_ocr

                        pix = page.get_pixmap(dpi=ocr_dpi)
                        png_bytes = pix.tobytes("png")
                        del pix
                        pix = None
                        ocr_txt, _engine = _run_image_ocr(png_bytes)
                        del png_bytes
                        if ocr_txt.strip():
                            page_texts.append(ocr_txt.strip())
                    except Exception:
                        if txt:
                            page_texts.append(txt)
                    finally:
                        if pix is not None:
                            del pix
            doc.close()
            return "\n\n".join(page_texts), None

        if file_type in {"JPG", "PNG"}:
            from app.services.ocr_service import _run_image_ocr

            img_bytes = path.read_bytes()
            txt, _engine = _run_image_ocr(img_bytes)
            return txt.strip(), None

        return "", f"Unsupported syllabus file type: {file_type}"
    except Exception as exc:
        return "", f"Text extraction failed: {exc}"


def parse_syllabus_structure(raw_text: str) -> list[ParsedUnit]:
    """
    Parse extracted syllabus text into Units -> Chapters -> Topics/Subtopics.
    Handles varied layouts gracefully and never fabricates units or chapters.
    """
    if not raw_text or not raw_text.strip():
        return []

    units: list[ParsedUnit] = []
    current_unit: Optional[ParsedUnit] = None
    current_chapter: Optional[ParsedChapter] = None

    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    for line in lines:
        # Skip boilerplate headers/separators
        if re.match(r"^[-=_*]{3,}$", line):
            continue

        unit_match = UNIT_RE.match(line)
        if unit_match:
            u_num = unit_match.group(1).strip()
            u_name = unit_match.group(2).strip(" -–—:.") or f"Unit {u_num}"
            current_unit = ParsedUnit(unit_number=u_num, unit_name=u_name[:240])
            units.append(current_unit)
            current_chapter = None
            continue

        chap_match = CHAPTER_RE.match(line)
        if chap_match:
            c_num = chap_match.group(1).strip()
            c_name = chap_match.group(2).strip(" -–—:.") or f"Chapter {c_num}"
            if current_unit is None:
                current_unit = ParsedUnit(unit_number="1", unit_name="General Syllabus")
                units.append(current_unit)
            current_chapter = ParsedChapter(chapter_number=c_num, chapter_name=c_name[:240])
            current_unit.chapters.append(current_chapter)
            continue

        num_match = NUMBERED_CHAPTER_RE.match(line)
        if num_match and len(line) <= 150:
            c_num = num_match.group(1).strip()
            c_name = num_match.group(2).strip()
            if "." in c_num and current_chapter is not None:
                current_chapter.topics.append(f"{c_num} {c_name}"[:240])
            else:
                if current_unit is None:
                    current_unit = ParsedUnit(unit_number="1", unit_name="General Syllabus")
                    units.append(current_unit)
                current_chapter = ParsedChapter(chapter_number=c_num, chapter_name=c_name[:240])
                current_unit.chapters.append(current_chapter)
            continue

        bullet_match = TOPIC_BULLET_RE.match(line)
        if bullet_match:
            topic_txt = bullet_match.group(1).strip()
            if current_unit is None:
                current_unit = ParsedUnit(unit_number="1", unit_name="General Syllabus")
                units.append(current_unit)
            if current_chapter is None:
                current_chapter = ParsedChapter(chapter_number="1", chapter_name=current_unit.unit_name)
                current_unit.chapters.append(current_chapter)
            current_chapter.topics.append(topic_txt[:240])
            continue

        # Handle comma/semicolon-separated topic lines under an existing chapter or unit
        if line.lower().startswith(("topics:", "topic:", "contents:", "subtopics:")):
            remainder = line.split(":", 1)[1].strip()
            if remainder:
                if current_unit is None:
                    current_unit = ParsedUnit(unit_number="1", unit_name="General Syllabus")
                    units.append(current_unit)
                if current_chapter is None:
                    current_chapter = ParsedChapter(chapter_number="1", chapter_name=current_unit.unit_name)
                    current_unit.chapters.append(current_chapter)
                for chunk in re.split(r"[;,]", remainder):
                    cleaned = chunk.strip(" .")
                    if len(cleaned) >= 2:
                        current_chapter.topics.append(cleaned[:240])
            continue

        # Fallback: attach descriptive line to active chapter topics if short
        if current_chapter is not None and 4 <= len(line) <= 180:
            if not re.match(r"^(page|board|class|medium|subject|academic year|syllabus)\b", line, re.IGNORECASE):
                current_chapter.topics.append(line)

    return units


def extract_and_parse_syllabus(file_path: str, file_type: str) -> SyllabusExtractionOutput:
    raw_text, error = extract_text_from_syllabus(file_path, file_type)
    if error:
        return SyllabusExtractionOutput(status="Failed", raw_text=raw_text, units=[], error=error)
    if not raw_text.strip():
        return SyllabusExtractionOutput(
            status="Failed",
            raw_text="",
            units=[],
            error="No readable text could be extracted from this syllabus file. Please add units and chapters manually.",
        )

    units = parse_syllabus_structure(raw_text)
    if units:
        return SyllabusExtractionOutput(status="Completed", raw_text=raw_text, units=units)
    return SyllabusExtractionOutput(
        status="Partial",
        raw_text=raw_text,
        units=[],
        error=(
            "Text was extracted, but no standard Unit/Chapter headings were automatically detected. "
            "Review the extracted text and add or edit units/chapters manually."
        ),
    )


def topics_to_json(topics: list[str]) -> str:
    return json.dumps([t.strip() for t in topics if str(t).strip()], ensure_ascii=False)


def json_to_topics(raw: Optional[str]) -> list[str]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
        return [str(x) for x in data] if isinstance(data, list) else []
    except Exception:
        return []
