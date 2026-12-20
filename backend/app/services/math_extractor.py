import io
import re
from typing import Optional

_PIX2TEXT_INSTANCE = None
_PIX2TEXT_CHECKED = False
_PIX2TEXT_AVAILABLE = False
_PIX2TEXT_ERROR: Optional[str] = None

# Patterns representing real mathematical expressions present in extracted text
INLINE_MATH_PATTERNS = [
    re.compile(r"(?:[A-Za-z0-9\)\]]+\s*[\^²³⁴⁵⁶⁷⁸⁹⁰]+\s*[A-Za-z0-9\(\)+-]*|[√∫∑∏≤≥≠±×÷πθαβγΔ∞∈∉⊂∪∩→⇒])"),
    re.compile(r"\b(?:sin|cos|tan|cot|sec|cosec|log|ln|lim|det)\s*(?:\^?\d*\s*)?[(\[]?[A-Za-z0-9θ°+\-*/.,\s]{1,20}[)\]]?", re.IGNORECASE),
    re.compile(r"\b(?:dy/dx|d²y/dx²|f'\(x\)|f\(x\)|g\(x\)|P\([A-Z]\))\s*=?\s*[^.,;\n]{0,30}"),
    re.compile(r"\b[a-zA-Z0-9]+\s*(?:\^?\d+|\s*[+\-*/]\s*[a-zA-Z0-9^]+\s*){1,}=\s*[a-zA-Z0-9+\-*/^().\s]+"),
    re.compile(r"\b\d+\s*/\s*\d+\b"),
]


def _load_pix2text():
    """Lazily initialize Pix2Text if installed in the active Python environment."""
    global _PIX2TEXT_INSTANCE, _PIX2TEXT_CHECKED, _PIX2TEXT_AVAILABLE, _PIX2TEXT_ERROR
    if _PIX2TEXT_CHECKED:
        return _PIX2TEXT_INSTANCE

    _PIX2TEXT_CHECKED = True
    try:
        from pix2text import Pix2Text  # type: ignore

        _PIX2TEXT_INSTANCE = Pix2Text.from_config()
        _PIX2TEXT_AVAILABLE = True
        _PIX2TEXT_ERROR = None
    except ImportError:
        _PIX2TEXT_AVAILABLE = False
        _PIX2TEXT_ERROR = (
            "Pix2Text is not installed in the current Python environment. "
            "Install it in a Python 3.10-3.12 environment for automatic LaTeX formula OCR."
        )
    except Exception as exc:
        _PIX2TEXT_AVAILABLE = False
        _PIX2TEXT_ERROR = f"Pix2Text could not be initialized: {exc}"

    return _PIX2TEXT_INSTANCE


def get_math_engine_info() -> str:
    """Return an honest description of the active mathematical expression extractor."""
    _load_pix2text()
    if _PIX2TEXT_AVAILABLE:
        return "Pix2Text (LaTeX formula OCR enabled)"
    return "Pix2Text unavailable in current env (inline math symbols preserved)"


def is_pix2text_available() -> bool:
    _load_pix2text()
    return _PIX2TEXT_AVAILABLE


def extract_latex_from_image_bytes(image_bytes: bytes) -> list[str]:
    """
    Run Pix2Text formula extraction on an image when Pix2Text is installed.
    Returns real LaTeX strings detected by Pix2Text, or [] when unavailable.
    Never fabricates fake math output.
    """
    p2t = _load_pix2text()
    if p2t is None:
        return []

    try:
        from PIL import Image

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        result = p2t.recognize_text_formula(image, resized_shape=768)
        if not result:
            return []

        latex_matches: list[str] = []
        if isinstance(result, str):
            # Pix2Text wraps detected formulas in $...$ or $$...$$
            for match in re.findall(r"\$\$(.+?)\$\$|\$(.+?)\$", result, flags=re.DOTALL):
                expr = (match[0] or match[1]).strip()
                if expr and expr not in latex_matches:
                    latex_matches.append(expr)
        elif isinstance(result, list):
            for item in result:
                if isinstance(item, dict) and item.get("type") in {"isolated", "embedding"}:
                    expr = str(item.get("text", "")).strip()
                    if expr and expr not in latex_matches:
                        latex_matches.append(expr)
        return latex_matches
    except Exception:
        return []


def detect_inline_math_expressions(text: str) -> list[str]:
    """
    Detect real mathematical expressions already present in extracted text
    (such as equations, powers, trig functions, calculus notation, or Unicode math).
    """
    if not text:
        return []

    found: list[str] = []
    for pattern in INLINE_MATH_PATTERNS:
        for match in pattern.finditer(text):
            snippet = re.sub(r"\s+", " ", match.group(0)).strip(" .,;:")
            if len(snippet) < 2:
                continue
            # Filter out plain date strings like 2025/2026 or single words
            if re.match(r"^\d{4}\s*/\s*\d{2,4}$", snippet):
                continue
            if snippet.lower() in {"sin", "cos", "tan", "log", "ln", "lim", "det"}:
                continue
            if snippet not in found:
                found.append(snippet)

    return found[:12]
