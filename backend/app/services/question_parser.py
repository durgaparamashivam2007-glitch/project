import re
from dataclasses import dataclass, field
from typing import Optional

from app.services.math_extractor import detect_inline_math_expressions
from app.services.ocr_service import PageExtraction

# Section / Part header lines, e.g. "PART - I", "PART II (2 Marks)", "SECTION - A"
SECTION_HEADER_RE = re.compile(
    r"^\s*(PART|SECTION)\s*[-–:]?\s*([IVX]+|[A-D]|\d+)\b(.*)$",
    re.IGNORECASE,
)

# Standalone instruction / noise lines to ignore when not inside a question
INSTRUCTION_NOISE_RE = re.compile(
    r"^\s*(note\s*:|instructions\s*:|time\s*:|maximum\s+marks|max\.?\s*marks|"
    r"total\s+marks|answer\s+all|answer\s+any|reg\.?\s*no|register\s+number|"
    r"tamil\s+nadu|samacheer\s+kalvi|page\s+\d+|p\.?t\.?o\.?)\b",
    re.IGNORECASE,
)

# Question starter patterns: "1.", "1)", "Q1.", "Q.1", "Q1:", "Question 1:"
QUESTION_START_RE = re.compile(
    r"^\s*(?:Q(?:uestion)?\.?\s*(\d{1,3})\s*[.):\-]|(\d{1,3})\s*[.)])\s*(.*)$",
    re.IGNORECASE,
)

# Subquestion starter patterns: "(i)", "i)", "(ii)", "(a)", "a)"
SUBQUESTION_LINE_RE = re.compile(
    r"^\s*(?:\(([ivx]+|[a-e])\)|([ivx]+|[a-e])\))\s+(.*)$",
    re.IGNORECASE,
)

# Inline MCQ option pattern: "(a) opt1 (b) opt2 (c) opt3 (d) opt4" or "a) ... b) ..."
INLINE_OPTION_SPLIT_RE = re.compile(
    r"(?:^|\s+)(?:\(([a-dA-D])\)|([a-dA-D])[.)])\s+"
)

# Standalone OR separator line: "OR", "(OR)", "[OR]", "--- OR ---"
OR_LINE_RE = re.compile(r"^\s*[-–—\[\(]*\s*OR\s*[-–—\]\)]*\s*$", re.IGNORECASE)

# Explicit inline OR split inside a single line: " ... (OR) ... " or " ... OR (b) ... "
OR_INLINE_RE = re.compile(r"\s+(?:\(OR\)|\[OR\]|OR)\s+(?=\(?[bB1-9iI]|[A-Z])")

# Marks patterns
MARKS_EXPLICIT_RE = re.compile(
    r"[\(\[]\s*(\d{1,2})\s*(?:marks?|m)\s*[\)\]]|[\(\[]\s*(\d{1,2})\s*[\)\]]\s*$|=\s*(\d{1,2})\s*marks?\s*$|\b(\d{1,2})\s*marks?\s*$",
    re.IGNORECASE,
)
SECTION_MARKS_RE = re.compile(
    r"(\d{1,2})\s*(?:marks?|mark)\s*(?:each)?|(\d{1,2})\s*[x×]\s*(\d{1,2})\s*=\s*(\d{1,3})",
    re.IGNORECASE,
)


@dataclass
class ParsedQuestion:
    order_index: int
    page_number: int
    section_name: Optional[str]
    question_number: str
    question_text: str
    marks: int
    question_type: str
    subquestions: list[dict[str, str]] = field(default_factory=list)
    options: list[dict[str, str]] = field(default_factory=list)
    has_or_alternative: bool = False
    or_alternative_text: Optional[str] = None
    math_expressions: list[str] = field(default_factory=list)
    extraction_source: str = "PyMuPDF"


def _extract_marks(text: str) -> tuple[str, Optional[int]]:
    """Extract marks notation from the end of a question line and return cleaned text."""
    match = MARKS_EXPLICIT_RE.search(text)
    if not match:
        return text.strip(), None

    val_str = next((g for g in match.groups() if g is not None), None)
    if val_str is None:
        return text.strip(), None

    marks = int(val_str)
    if marks <= 0 or marks > 50:
        return text.strip(), None

    cleaned = (text[: match.start()] + text[match.end() :]).strip(" -–:,\t")
    return cleaned.strip(), marks


def _infer_section_marks(text: str) -> Optional[int]:
    m = SECTION_MARKS_RE.search(text)
    if not m:
        return None
    if m.group(1):
        val = int(m.group(1))
        return val if 1 <= val <= 20 else None
    if m.group(3):
        val = int(m.group(3))
        return val if 1 <= val <= 20 else None
    return None


def _extract_inline_options(text: str) -> tuple[str, list[dict[str, str]]]:
    """Detect inline MCQ options like '(a) 10 (b) 20 (c) 30 (d) 40' in a single string."""
    matches = list(INLINE_OPTION_SPLIT_RE.finditer(text))
    if len(matches) < 2:
        return text, []

    labels = [(m.group(1) or m.group(2)).lower() for m in matches]
    # Confirm labels follow standard MCQ sequence starting at 'a'
    if labels[0] != "a":
        return text, []
    expected = ["a", "b", "c", "d"][: len(labels)]
    if labels != expected:
        return text, []

    stem = text[: matches[0].start()].strip()
    options: list[dict[str, str]] = []
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        opt_text = text[start:end].strip(" ,;\t")
        if opt_text:
            options.append({"label": f"({labels[i]})", "text": opt_text})

    if len(options) >= 2:
        return stem, options
    return text, []


def _classify_question_type(
    marks: int, options: list[dict[str, str]], math_expressions: list[str]
) -> str:
    if len(options) >= 2:
        return "MCQ"
    if marks >= 5:
        return "Long Answer"
    if marks == 1:
        return "Very Short Answer"
    if math_expressions and marks >= 2:
        return "Numerical / Problem"
    return "Short Answer"


def _finalize_question(draft: dict, order_index: int) -> Optional[ParsedQuestion]:
    body_lines: list[str] = draft["body_lines"]
    alt_lines: list[str] = draft["alt_lines"]
    raw_options: list[dict[str, str]] = draft["options"]
    raw_subquestions: list[dict[str, str]] = draft["subquestions"]
    explicit_marks: Optional[int] = draft["marks"]
    section_default_marks: Optional[int] = draft["section_default_marks"]
    has_or = bool(draft["has_or"])

    full_body = " ".join(line.strip() for line in body_lines if line.strip()).strip()
    full_alt = " ".join(line.strip() for line in alt_lines if line.strip()).strip()

    # Check inline OR if not already split by standalone OR line
    if not has_or and full_body:
        or_match = OR_INLINE_RE.search(full_body)
        if or_match:
            left = full_body[: or_match.start()].strip()
            right = full_body[or_match.end() :].strip()
            if left and right:
                full_body = left
                full_alt = right
                has_or = True

    # Check inline MCQ options if not already extracted line-by-line
    if not raw_options and full_body:
        stem, inline_opts = _extract_inline_options(full_body)
        if inline_opts:
            full_body = stem
            raw_options = inline_opts

    # If subquestions are actually a..d MCQ options (e.g. a), b), c), d) on separate lines)
    if not raw_options and len(raw_subquestions) >= 3:
        sub_labels = [sq["label"].strip("().").lower() for sq in raw_subquestions]
        if sub_labels in (["a", "b", "c"], ["a", "b", "c", "d"]):
            raw_options = raw_subquestions
            raw_subquestions = []

    # Extract trailing marks from question text or alt text
    if explicit_marks is None and full_body:
        full_body, found_marks = _extract_marks(full_body)
        if found_marks is not None:
            explicit_marks = found_marks
    if explicit_marks is None and full_alt:
        full_alt, found_alt_marks = _extract_marks(full_alt)
        if found_alt_marks is not None:
            explicit_marks = found_alt_marks

    if not full_body and not raw_subquestions and not full_alt:
        return None

    marks = explicit_marks or section_default_marks or (1 if len(raw_options) >= 2 else 2)

    combined_for_math = " ".join(
        [
            full_body,
            full_alt,
            " ".join(o["text"] for o in raw_options),
            " ".join(s["text"] for s in raw_subquestions),
        ]
    )
    math_expressions = list(draft.get("page_math", []))
    for expr in detect_inline_math_expressions(combined_for_math):
        if expr not in math_expressions:
            math_expressions.append(expr)

    question_text = full_body if full_body else "(See subquestions below)"
    q_type = _classify_question_type(marks, raw_options, math_expressions)

    return ParsedQuestion(
        order_index=order_index,
        page_number=draft["page_number"],
        section_name=draft["section_name"],
        question_number=draft["question_number"],
        question_text=question_text,
        marks=marks,
        question_type=q_type,
        subquestions=raw_subquestions,
        options=raw_options,
        has_or_alternative=has_or,
        or_alternative_text=full_alt or None,
        math_expressions=math_expressions[:15],
        extraction_source=draft["extraction_source"],
    )


def parse_questions_from_pages(pages: list[PageExtraction]) -> list[ParsedQuestion]:
    """
    Parse structured Tamil Nadu State Board question items from extracted page text,
    preserving exact question order, original page numbers, subquestions, MCQ options,
    marks, OR alternatives, and mathematical expressions.
    """
    current_section: Optional[str] = None
    section_default_marks: Optional[int] = None
    parsed: list[ParsedQuestion] = []
    current_draft: Optional[dict] = None
    in_or_block = False

    def flush_current():
        nonlocal current_draft, in_or_block
        if current_draft is not None:
            item = _finalize_question(current_draft, len(parsed) + 1)
            if item is not None:
                parsed.append(item)
        current_draft = None
        in_or_block = False

    for page in pages:
        raw_lines = page.text.splitlines()
        for raw_line in raw_lines:
            line = raw_line.strip()
            if not line:
                continue

            # Detect Section / Part headers
            sec_match = SECTION_HEADER_RE.match(line)
            if sec_match and len(line) <= 90:
                flush_current()
                current_section = f"{sec_match.group(1).upper()} - {sec_match.group(2).upper()}"
                inferred = _infer_section_marks(line)
                if inferred is not None:
                    section_default_marks = inferred
                continue

            # Detect instruction lines that specify section marks
            if INSTRUCTION_NOISE_RE.match(line):
                inferred = _infer_section_marks(line)
                if inferred is not None:
                    section_default_marks = inferred
                continue

            # Detect standalone OR separator line
            if OR_LINE_RE.match(line) and current_draft is not None:
                current_draft["has_or"] = True
                in_or_block = True
                continue

            # Detect new numbered question start
            q_match = QUESTION_START_RE.match(line)
            if q_match:
                num_str = q_match.group(1) or q_match.group(2)
                remainder = (q_match.group(3) or "").strip()
                num_val = int(num_str)

                # Guard against false positives like years ("2025.") or giant numbers
                if 1 <= num_val <= 150:
                    flush_current()
                    cleaned_rem, line_marks = _extract_marks(remainder)
                    source_label = page.ocr_engine
                    if page.math_latex:
                        source_label = f"{source_label} + Pix2Text"
                    current_draft = {
                        "page_number": page.page_number,
                        "section_name": current_section,
                        "section_default_marks": section_default_marks,
                        "question_number": f"Q{num_val}",
                        "body_lines": [cleaned_rem] if cleaned_rem else [],
                        "alt_lines": [],
                        "options": [],
                        "subquestions": [],
                        "marks": line_marks,
                        "has_or": False,
                        "extraction_source": source_label,
                        "page_math": list(page.math_latex) if num_val == 1 else [],
                    }
                    continue

            if current_draft is None:
                # Ignore stray header lines before Q1 unless it's a marks instruction
                inferred = _infer_section_marks(line)
                if inferred is not None:
                    section_default_marks = inferred
                continue

            # Check subquestion / option line inside current question
            sub_match = SUBQUESTION_LINE_RE.match(line)
            if sub_match and not in_or_block:
                label_raw = (sub_match.group(1) or sub_match.group(2)).lower()
                sub_text = sub_match.group(3).strip()
                cleaned_sub, sub_marks = _extract_marks(sub_text)

                # Check if multiple MCQ options appear on this line starting with (a)
                if label_raw == "a":
                    _, maybe_opts = _extract_inline_options(line)
                    if maybe_opts:
                        current_draft["options"].extend(maybe_opts)
                        continue

                if label_raw in {"a", "b", "c", "d"} and sub_marks is None:
                    current_draft["subquestions"].append(
                        {"label": f"({label_raw})", "text": cleaned_sub}
                    )
                else:
                    if sub_marks is not None and current_draft["marks"] is None:
                        current_draft["marks"] = sub_marks
                    current_draft["subquestions"].append(
                        {"label": f"({label_raw})", "text": cleaned_sub}
                    )
                continue

            # Regular continuation line
            if in_or_block:
                current_draft["alt_lines"].append(line)
            else:
                current_draft["body_lines"].append(line)

    flush_current()
    return parsed
