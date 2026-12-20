import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from app.services.math_extractor import extract_latex_from_image_bytes, get_math_engine_info

# Minimum non-whitespace characters for a PDF page to be treated as selectable digital text
DIGITAL_TEXT_MIN_CHARS = 40

_NATIVE_PADDLE_INSTANCE = None
_NATIVE_PADDLE_CHECKED = False
_RAPID_OCR_INSTANCE = None
_RAPID_OCR_CHECKED = False


class OCRExtractionError(Exception):
    """Raised when a document is unreadable, corrupt, encrypted, or OCR engines fail."""


@dataclass
class PageExtraction:
    page_number: int
    source_type: str  # "digital" | "scanned" | "image"
    ocr_engine: str
    text: str
    math_latex: list[str] = field(default_factory=list)


@dataclass
class DocumentExtractionResult:
    pdf_type: str  # "digital" | "scanned" | "mixed" | "image"
    page_count: int
    ocr_engine: str
    math_engine: str
    pages: list[PageExtraction]
    raw_text: str


def _get_native_paddleocr():
    """Attempt to initialize native PaddleOCR if paddlepaddle + paddleocr are installed."""
    global _NATIVE_PADDLE_INSTANCE, _NATIVE_PADDLE_CHECKED
    if _NATIVE_PADDLE_CHECKED:
        return _NATIVE_PADDLE_INSTANCE
    _NATIVE_PADDLE_CHECKED = True
    try:
        from paddleocr import PaddleOCR  # type: ignore

        _NATIVE_PADDLE_INSTANCE = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
    except Exception:
        _NATIVE_PADDLE_INSTANCE = None
    return _NATIVE_PADDLE_INSTANCE


def _get_rapid_ocr():
    """Initialize RapidOCR (ONNX Runtime engine executing official PaddleOCR PP-OCR models)."""
    global _RAPID_OCR_INSTANCE, _RAPID_OCR_CHECKED
    if _RAPID_OCR_CHECKED:
        return _RAPID_OCR_INSTANCE
    _RAPID_OCR_CHECKED = True
    try:
        from rapidocr_onnxruntime import RapidOCR  # type: ignore

        _RAPID_OCR_INSTANCE = RapidOCR()
    except Exception as exc:
        _RAPID_OCR_INSTANCE = None
        raise OCRExtractionError(
            "OCR engine (PaddleOCR / RapidOCR ONNX) is not installed or failed to initialize. "
            f"Details: {exc}"
        ) from exc
    return _RAPID_OCR_INSTANCE


def _group_ocr_boxes_into_lines(boxes_with_text: list[tuple[float, float, str]]) -> str:
    """
    Sort OCR detections in reading order and merge tokens lying on the same horizontal row
    so right-aligned marks like '[2 Marks]' stay on the same line as their question.
    """
    if not boxes_with_text:
        return ""

    # Sort primarily by y-center, secondarily by x-left
    sorted_items = sorted(boxes_with_text, key=lambda item: (item[0], item[1]))
    lines: list[list[tuple[float, float, str]]] = []

    for y_center, x_left, text in sorted_items:
        if not text.strip():
            continue
        if not lines:
            lines.append([(y_center, x_left, text.strip())])
            continue

        current_line = lines[-1]
        avg_y = sum(item[0] for item in current_line) / len(current_line)
        if abs(y_center - avg_y) <= 16.0:
            current_line.append((y_center, x_left, text.strip()))
        else:
            lines.append([(y_center, x_left, text.strip())])

    merged_lines = []
    for line in lines:
        line.sort(key=lambda item: item[1])
        merged_lines.append(" ".join(item[2] for item in line))

    return "\n".join(merged_lines)


def _run_image_ocr(image_bytes: bytes) -> tuple[str, str]:
    """
    Run OCR on raw image bytes using native PaddleOCR if installed, otherwise
    RapidOCR ONNX Runtime (PaddleOCR PP-OCR models).
    Returns (extracted_text, engine_label).
    """
    try:
        import numpy as np
        from PIL import Image
    except ImportError as exc:
        raise OCRExtractionError(
            "Image libraries (Pillow / NumPy) are missing. Run pip install pillow numpy."
        ) from exc

    try:
        img = Image.open(io.BytesIO(image_bytes))
        img.load()
        width, height = img.size
        if width < 32 or height < 32:
            raise OCRExtractionError(
                f"Image resolution ({width}x{height}) is too small to read text reliably."
            )
        rgb_img = img.convert("RGB")
        np_img = np.array(rgb_img)
    except OCRExtractionError:
        raise
    except Exception as exc:
        raise OCRExtractionError(
            "The uploaded image file is corrupted or unreadable."
        ) from exc

    # 1. Try native PaddleOCR (e.g., on Python 3.10-3.12 with paddlepaddle installed)
    native_ocr = _get_native_paddleocr()
    if native_ocr is not None:
        try:
            raw_result = native_ocr.ocr(np_img, cls=True)
            items: list[tuple[float, float, str]] = []
            for block in raw_result or []:
                for entry in block or []:
                    if not entry or len(entry) < 2:
                        continue
                    box, rec = entry[0], entry[1]
                    text = rec[0] if isinstance(rec, (list, tuple)) else str(rec)
                    y_center = sum(pt[1] for pt in box) / len(box)
                    x_left = min(pt[0] for pt in box)
                    items.append((y_center, x_left, str(text)))
            return _group_ocr_boxes_into_lines(items), "PaddleOCR"
        except Exception as exc:
            raise OCRExtractionError(f"PaddleOCR failed to read the image: {exc}") from exc

    # 2. Run RapidOCR ONNX (executes PaddleOCR PP-OCR detection + recognition models)
    rapid_ocr = _get_rapid_ocr()
    try:
        result, _elapsed = rapid_ocr(np_img)
    except Exception as exc:
        raise OCRExtractionError(f"OCR engine failed to process the image: {exc}") from exc

    if not result:
        return "", "PaddleOCR (PP-OCR via RapidOCR ONNX)"

    items = []
    for entry in result:
        if not entry or len(entry) < 2:
            continue
        box, text = entry[0], entry[1]
        y_center = sum(pt[1] for pt in box) / len(box)
        x_left = min(pt[0] for pt in box)
        items.append((y_center, x_left, str(text)))

    return _group_ocr_boxes_into_lines(items), "PaddleOCR (PP-OCR via RapidOCR ONNX)"


def _extract_pdf(file_path: Path) -> DocumentExtractionResult:
    try:
        import pymupdf as fitz  # PyMuPDF
    except ImportError as exc:
        raise OCRExtractionError(
            "PyMuPDF (fitz) is not installed. Run pip install pymupdf."
        ) from exc

    try:
        doc = fitz.open(str(file_path))
    except Exception as exc:
        raise OCRExtractionError(
            "Unable to open PDF document. The file may be corrupted or invalid."
        ) from exc

    try:
        if doc.needs_pass:
            raise OCRExtractionError(
                "This PDF is password-protected. Please upload an unlocked question paper PDF."
            )
        if doc.page_count == 0:
            raise OCRExtractionError("The PDF document contains zero pages.")

        pages: list[PageExtraction] = []
        digital_pages = 0
        scanned_pages = 0
        engines_used: list[str] = []

        for idx in range(doc.page_count):
            page = doc[idx]
            page_num = idx + 1
            selectable_text = (page.get_text("text", sort=True) or "").strip()
            non_ws_count = len("".join(selectable_text.split()))

            if non_ws_count >= DIGITAL_TEXT_MIN_CHARS:
                digital_pages += 1
                engine_label = "PyMuPDF"
                if engine_label not in engines_used:
                    engines_used.append(engine_label)
                pages.append(
                    PageExtraction(
                        page_number=page_num,
                        source_type="digital",
                        ocr_engine=engine_label,
                        text=selectable_text,
                        math_latex=[],
                    )
                )
            else:
                # Page has little/no selectable text -> treat as scanned and run OCR
                scanned_pages += 1
                pix = page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0), alpha=False)
                png_bytes = pix.tobytes("png")
                ocr_text, ocr_label = _run_image_ocr(png_bytes)
                math_latex = extract_latex_from_image_bytes(png_bytes)

                combined_text = ocr_text.strip()
                if selectable_text and not combined_text:
                    combined_text = selectable_text

                if ocr_label not in engines_used:
                    engines_used.append(ocr_label)

                pages.append(
                    PageExtraction(
                        page_number=page_num,
                        source_type="scanned",
                        ocr_engine=ocr_label,
                        text=combined_text,
                        math_latex=math_latex,
                    )
                )

        if digital_pages > 0 and scanned_pages == 0:
            pdf_type = "digital"
        elif scanned_pages > 0 and digital_pages == 0:
            pdf_type = "scanned"
        else:
            pdf_type = "mixed"

        raw_parts = []
        for p in pages:
            raw_parts.append(f"--- Page {p.page_number} ({p.source_type}) ---\n{p.text}")
        raw_text = "\n\n".join(raw_parts).strip()

        if len("".join(p.text for p in pages).strip()) == 0:
            raise OCRExtractionError(
                "No readable text was found on any page of this PDF. "
                "Ensure the scan is clear and legible."
            )

        return DocumentExtractionResult(
            pdf_type=pdf_type,
            page_count=doc.page_count,
            ocr_engine=" + ".join(engines_used),
            math_engine=get_math_engine_info(),
            pages=pages,
            raw_text=raw_text,
        )
    finally:
        doc.close()


def _extract_image_file(file_path: Path) -> DocumentExtractionResult:
    try:
        image_bytes = file_path.read_bytes()
    except OSError as exc:
        raise OCRExtractionError(f"Could not read image file from storage: {exc}") from exc

    ocr_text, ocr_label = _run_image_ocr(image_bytes)
    math_latex = extract_latex_from_image_bytes(image_bytes)

    if not ocr_text.strip():
        raise OCRExtractionError(
            "No readable text could be detected in this image. "
            "Please upload a clearer, well-lit scan or photo."
        )

    page = PageExtraction(
        page_number=1,
        source_type="image",
        ocr_engine=ocr_label,
        text=ocr_text.strip(),
        math_latex=math_latex,
    )
    return DocumentExtractionResult(
        pdf_type="image",
        page_count=1,
        ocr_engine=ocr_label,
        math_engine=get_math_engine_info(),
        pages=[page],
        raw_text=f"--- Page 1 (image) ---\n{page.text}",
    )


def extract_document(file_path: str, file_type: str) -> DocumentExtractionResult:
    """
    Dispatch document extraction based on verified file type:
    - PDF: PyMuPDF digital detection + selectable text extraction, PaddleOCR fallback for scanned pages
    - JPG / PNG: PaddleOCR (or PP-OCR via RapidOCR ONNX) + optional Pix2Text math extraction
    """
    path = Path(file_path).resolve()
    if not path.is_file():
        raise OCRExtractionError("Uploaded file could not be found on server storage.")

    normalized_type = (file_type or "").upper()
    if normalized_type == "PDF":
        return _extract_pdf(path)
    if normalized_type in {"JPG", "JPEG", "PNG"}:
        return _extract_image_file(path)

    raise OCRExtractionError(f"Unsupported file type for extraction: '{file_type}'.")
