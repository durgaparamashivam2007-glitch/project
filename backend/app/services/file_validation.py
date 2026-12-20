import os
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from fastapi import HTTPException, UploadFile, status

from app.config import MAX_FILE_SIZE_BYTES, MAX_FILE_SIZE_MB, UPLOAD_DIR

EXTENSION_MAP = {
    ".pdf": ("PDF", "pdf", "application/pdf"),
    ".jpg": ("JPG", "jpg", "image/jpeg"),
    ".jpeg": ("JPG", "jpg", "image/jpeg"),
    ".png": ("PNG", "png", "image/png"),
}

CHUNK_SIZE = 64 * 1024  # 64 KB chunks


@dataclass
class ValidatedUploadResult:
    storage_filename: str
    original_filename: str
    file_type: str
    file_size: int
    file_path: str
    media_type: str


def detect_actual_file_type(header: bytes) -> Optional[str]:
    """Identify file format from magic byte signatures rather than extension."""
    if header.startswith(b"%PDF-"):
        return "PDF"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if header.startswith(b"\xff\xd8\xff"):
        return "JPG"
    return None


def sanitize_original_filename(raw_filename: Optional[str]) -> tuple[str, str]:
    """
    Validate and sanitize the uploaded filename to prevent path traversal and unsafe characters.
    Returns (safe_display_filename, lowercase_extension).
    """
    if not raw_filename or not raw_filename.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must have a valid filename.",
        )

    if "\x00" in raw_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsafe filename rejected (null byte detected).",
        )

    # Reject explicit path traversal attempts
    normalized = raw_filename.replace("\\", "/")
    if ".." in normalized.split("/") or normalized.startswith("/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsafe filename rejected (path traversal sequence detected).",
        )

    basename = os.path.basename(normalized).strip()
    if not basename or basename in {".", ".."}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename.",
        )

    stem, ext = os.path.splitext(basename)
    ext_lower = ext.lower()
    if ext_lower not in EXTENSION_MAP:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Only PDF, JPG, and PNG files are allowed.",
        )

    safe_stem = re.sub(r"[^A-Za-z0-9._ -]+", "_", stem).strip(" ._")
    if not safe_stem:
        safe_stem = "question_paper"

    safe_display_name = f"{safe_stem[:180]}{ext_lower}"
    return safe_display_name, ext_lower


async def validate_and_save_upload(upload: UploadFile) -> ValidatedUploadResult:
    """
    Validate file extension, magic bytes signature, content-extension match,
    file size limit (<= 20 MB), and save securely with a UUID filename.
    """
    safe_display_name, ext_lower = sanitize_original_filename(upload.filename)
    expected_type, canonical_ext, media_type = EXTENSION_MAP[ext_lower]

    storage_filename = f"{uuid.uuid4().hex}.{canonical_ext}"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target_path = (UPLOAD_DIR / storage_filename).resolve()

    if UPLOAD_DIR not in target_path.parents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid storage destination path.",
        )

    total_bytes = 0
    header_buffer = bytearray()

    try:
        with open(target_path, "wb") as out_file:
            while True:
                chunk = await upload.read(CHUNK_SIZE)
                if not chunk:
                    break

                total_bytes += len(chunk)
                if total_bytes > MAX_FILE_SIZE_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail=f"File size exceeds the maximum allowed limit of {MAX_FILE_SIZE_MB} MB.",
                    )

                if len(header_buffer) < 16:
                    needed = 16 - len(header_buffer)
                    header_buffer.extend(chunk[:needed])

                out_file.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty.",
            )

        actual_type = detect_actual_file_type(bytes(header_buffer))
        if actual_type is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Invalid file content. The file signature does not match a valid PDF, JPG, or PNG document."
                ),
            )

        if actual_type != expected_type:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"File extension mismatch: '{safe_display_name}' has a '{ext_lower}' extension, "
                    f"but its actual content is {actual_type}."
                ),
            )

        return ValidatedUploadResult(
            storage_filename=storage_filename,
            original_filename=safe_display_name,
            file_type=actual_type,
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
            detail="Failed to process uploaded file.",
        ) from exc
    finally:
        await upload.close()


def remove_saved_file(file_path: str) -> None:
    """Best-effort cleanup if database persistence fails after file write."""
    try:
        path = Path(file_path).resolve()
        if UPLOAD_DIR in path.parents and path.exists():
            path.unlink()
    except OSError:
        pass
