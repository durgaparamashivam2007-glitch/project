import re
from typing import Optional


def assess_question_quality(
    question_number: str,
    question_text: str,
    question_type: Optional[str] = None,
    marks: Optional[int] = None,
    options: Optional[list] = None,
    extraction_source: Optional[str] = None,
    seen_numbers: Optional[set[str]] = None,
) -> tuple[str, list[str]]:
    """
    Evaluate an OCR-extracted digitised question and classify it as:
      - 'Clear': clean extraction ready for quick teacher confirmation
      - 'Doubtful': needs careful teacher inspection against the original image/PDF

    Returns (verification_flag, doubtful_reasons).
    """
    reasons: list[str] = []
    text = (question_text or "").strip()
    qnum = (question_number or "").strip()
    qtype = (question_type or "").strip()
    src = (extraction_source or "").lower()

    if len(text) < 15:
        reasons.append("Extracted text is very short (possible truncated OCR).")

    # Garbled / replacement / mojibake characters
    if any(ch in text for ch in ("\ufffd", "□", "■", "¤", "§")):
        reasons.append("Contains unrecognized or garbled OCR characters.")

    # High ratio of unusual symbol noise
    if text:
        alnum_count = sum(1 for c in text if c.isalnum() or c.isspace())
        noise_ratio = 1.0 - (alnum_count / len(text))
        if noise_ratio > 0.35:
            reasons.append("High symbol/punctuation ratio (check formatting or math).")

    # Broken / repeated OCR punctuation or stray pipes/tildes
    if re.search(r"(\|\||~~|__+|\\?\{[^}]{0,1}$|\?\?\?)", text):
        reasons.append("Possible broken OCR characters or formatting artifacts.")

    # Incomplete MCQ options
    if qtype.upper() == "MCQ":
        opt_count = len(options or [])
        if opt_count < 4:
            reasons.append(f"MCQ has only {opt_count} detected option(s) (expected 4).")

    # Missing or unusual marks
    if marks is None or marks <= 0:
        reasons.append("Marks could not be detected reliably.")

    # Duplicate question number within the same paper
    if seen_numbers is not None and qnum:
        norm_num = qnum.lower()
        if norm_num in seen_numbers:
            reasons.append(f"Duplicate question number '{qnum}' detected in paper.")
        else:
            seen_numbers.add(norm_num)

    # Scanned OCR with math placeholders warrants human eye-check
    if ("ocr" in src or "scan" in src) and re.search(r"[=∫∑√±≤≥÷×]|\\frac|\^", text):
        reasons.append("Scanned math/equation detected — verify symbols against image.")

    return ("Doubtful" if reasons else "Clear", reasons)
