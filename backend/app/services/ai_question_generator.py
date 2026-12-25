import json
import os
import re
from typing import Optional

import httpx
from pydantic import BaseModel, Field

from app.config import (
    AI_PROVIDER,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    OPENAI_API_KEY,
    OPENAI_BASE_URL,
    OPENAI_MODEL,
)

PLACEHOLDER_KEY_VALUES = {
    "",
    "your_api_key_here",
    "your_gemini_api_key_here",
    "your_openai_api_key_here",
    "replace_with_your_api_key",
    "changeme",
    "none",
}


class AIProviderUnavailableError(Exception):
    """Raised when an AI API call fails or no valid key is configured."""

    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message)
        self.status_code = status_code


class _OptionItem(BaseModel):
    label: str
    text: str


class _GeneratedQuestionItem(BaseModel):
    question_text: str
    options: list[_OptionItem] = Field(default_factory=list)
    or_alternative_text: Optional[str] = None
    difficulty: str = "Medium"
    unit_name: Optional[str] = None
    chapter_name: Optional[str] = None
    topic_name: Optional[str] = None


class _GeneratedSectionItem(BaseModel):
    section_index: int
    questions: list[_GeneratedQuestionItem]


class _GeneratedPaperSchema(BaseModel):
    sections: list[_GeneratedSectionItem]


def _is_usable_key(raw: str) -> bool:
    cleaned = (raw or "").strip().strip('"').strip("'")
    if not cleaned:
        return False
    return cleaned.lower() not in PLACEHOLDER_KEY_VALUES


def _scrub_secret(text: str, *secrets: str) -> str:
    """Guarantee API keys can never leak into returned errors or logs."""
    result = str(text or "")
    for secret in secrets:
        s = (secret or "").strip()
        if s and len(s) >= 6:
            result = result.replace(s, "[REDACTED]")
    # Also scrub common query-string API key fragments
    result = re.sub(r"([?&]key=)[^&\s\"']+", r"\1[REDACTED]", result, flags=re.IGNORECASE)
    return result


def _read_runtime_ai_env() -> tuple[str, str, str, str, str, str]:
    """Read AI configuration favoring live environment values with config defaults."""
    provider = os.getenv("AI_PROVIDER", AI_PROVIDER or "gemini").strip().lower()
    gemini_key = os.getenv("GEMINI_API_KEY", GEMINI_API_KEY).strip()
    gemini_model = os.getenv("GEMINI_MODEL", GEMINI_MODEL or "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    openai_key = os.getenv("OPENAI_API_KEY", OPENAI_API_KEY).strip()
    openai_url = (
        os.getenv("OPENAI_BASE_URL", OPENAI_BASE_URL or "https://api.openai.com/v1")
        .strip()
        .rstrip("/")
    )
    openai_model = os.getenv("OPENAI_MODEL", OPENAI_MODEL or "gpt-4o-mini").strip() or "gpt-4o-mini"
    return provider, gemini_key, gemini_model, openai_key, openai_url, openai_model


def get_ai_provider_status() -> dict:
    """Return honest provider availability without ever exposing secret API keys."""
    provider_pref, gemini_key, gemini_model, openai_key, _openai_url, openai_model = (
        _read_runtime_ai_env()
    )
    has_gemini = _is_usable_key(gemini_key)
    has_openai = _is_usable_key(openai_key)

    selected: Optional[str] = None
    model: Optional[str] = None

    # Google Gemini is the primary provider; fall back to OpenAI only if configured.
    if provider_pref == "openai" and has_openai:
        selected, model = "openai", openai_model
    elif provider_pref == "gemini" and has_gemini:
        selected, model = "gemini", gemini_model
    elif has_gemini:
        selected, model = "gemini", gemini_model
    elif has_openai:
        selected, model = "openai", openai_model

    if selected:
        msg = f"AI generation ready using {selected.upper()} ({model})."
    elif gemini_key and not has_gemini:
        msg = (
            "GEMINI_API_KEY in backend/.env is still a placeholder value. "
            "Replace it with a valid Google Gemini API key from Google AI Studio and restart the backend server."
        )
    else:
        msg = (
            "GEMINI_API_KEY is not configured in backend/.env. "
            "Add GEMINI_API_KEY=<your real key> (primary) or OPENAI_API_KEY to backend/.env "
            "and restart the backend server to enable syllabus-based AI question generation."
        )

    return {
        "configured": selected is not None,
        "primary_provider": "gemini",
        "active_provider": selected,
        "model": model,
        "gemini_configured": has_gemini,
        "openai_configured": has_openai,
        "message": msg,
    }


def _extract_json_block(raw: str) -> dict:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("AI provider did not return a valid JSON object.")
    return json.loads(text[start : end + 1])


def _classify_gemini_error(exc: Exception, model: str, secret_key: str) -> AIProviderUnavailableError:
    raw = _scrub_secret(str(exc), secret_key)
    low = raw.lower()

    if "api_key_invalid" in low or "api key not valid" in low or "invalid api key" in low or "unauthenticated" in low or "401" in low:
        return AIProviderUnavailableError(
            "Invalid GEMINI_API_KEY. Please verify your API key in Google AI Studio and update backend/.env.",
            status_code=401,
        )
    if "permission_denied" in low or "403" in low:
        return AIProviderUnavailableError(
            "Access denied by Google Gemini API. Check that the API key has Generative Language API access enabled.",
            status_code=403,
        )
    if "resource_exhausted" in low or "quota" in low or "rate limit" in low or "429" in low:
        return AIProviderUnavailableError(
            "Google Gemini API quota or rate limit exceeded. Wait a moment or check your billing/quota limits.",
            status_code=429,
        )
    if "unavailable" in low or "high demand" in low or "overloaded" in low or "503" in low:
        return AIProviderUnavailableError(
            f"Google Gemini ({model}) is temporarily experiencing high demand. Please wait a few seconds and click Retry.",
            status_code=503,
        )
    if "not found" in low or "not supported" in low or "404" in low:
        return AIProviderUnavailableError(
            f"Gemini model '{model}' is not available or unsupported. Set GEMINI_MODEL=gemini-3.5-flash-lite in backend/.env.",
            status_code=400,
        )
    if any(tok in low for tok in ("timeout", "timed out", "deadline", "connection", "network", "dns", "nodename", "unreachable")):
        return AIProviderUnavailableError(
            "Network error or timeout while connecting to Google Gemini API. Please retry.",
            status_code=503,
        )
    return AIProviderUnavailableError(
        f"Google Gemini API error: {raw[:260]}",
        status_code=502,
    )


def _is_transient_gemini_error(exc: Exception) -> bool:
    low = str(exc or "").lower()
    return any(
        tok in low
        for tok in ("503", "unavailable", "high demand", "overloaded", "deadline", "timed out", "timeout")
    )


def _call_gemini_sdk(
    system_prompt: str,
    user_prompt: str,
    api_key: str,
    model: str,
    response_schema=None,
) -> tuple[dict, str]:
    import time

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise AIProviderUnavailableError(
            "Google Gemini SDK ('google-genai') is not installed. Run pip install -r requirements.txt in backend.",
            status_code=503,
        ) from exc

    # Candidate real Gemini models: configured primary first, then live fallback Flash-Lite models
    candidates: list[str] = []
    for m in (model, "gemini-3.1-flash-lite", "gemini-2.5-flash-lite"):
        if m and m not in candidates:
            candidates.append(m)

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=55000),
    )
    config_kwargs = {
        "system_instruction": system_prompt,
        "temperature": 0.35,
        "response_mime_type": "application/json",
    }
    if response_schema is not None:
        config_kwargs["response_schema"] = response_schema
    gen_config = types.GenerateContentConfig(**config_kwargs)

    last_exc: Optional[Exception] = None
    last_model = model

    for cand_model in candidates:
        max_attempts = 2 if cand_model == model else 1
        for attempt in range(max_attempts):
            try:
                response = client.models.generate_content(
                    model=cand_model,
                    contents=user_prompt,
                    config=gen_config,
                )
                raw_text = getattr(response, "text", None) or ""
                parsed_obj = getattr(response, "parsed", None)
                if parsed_obj is not None and hasattr(parsed_obj, "model_dump"):
                    return parsed_obj.model_dump(), f"gemini:{cand_model}"
                if not raw_text.strip():
                    last_exc = AIProviderUnavailableError(
                        "Google Gemini returned an empty response. Please retry.",
                        status_code=502,
                    )
                    last_model = cand_model
                    continue
                return _extract_json_block(raw_text), f"gemini:{cand_model}"
            except AIProviderUnavailableError:
                raise
            except Exception as exc:
                last_exc = exc
                last_model = cand_model
                low = str(exc or "").lower()
                # Never retry auth/key errors
                if any(tok in low for tok in ("401", "403", "api_key_invalid", "invalid api key", "api key not valid", "permission_denied")):
                    raise _classify_gemini_error(exc, cand_model, api_key) from exc
                # If a fallback model isn't found (404), silently advance to next candidate
                if cand_model != model and any(tok in low for tok in ("404", "not found", "not supported")):
                    break
                if _is_transient_gemini_error(exc):
                    if attempt + 1 < max_attempts:
                        time.sleep(1.5)
                        continue
                    # Move to next fallback Gemini model on 503 / high demand / timeout
                    break
                # Non-transient error on primary model
                raise _classify_gemini_error(exc, cand_model, api_key) from exc

    if isinstance(last_exc, AIProviderUnavailableError):
        raise last_exc
    raise _classify_gemini_error(
        last_exc or RuntimeError("Gemini generation failed"),
        last_model,
        api_key,
    ) from last_exc


def _call_openai_compat(
    system_prompt: str,
    user_prompt: str,
    api_key: str,
    base_url: str,
    model: str,
) -> tuple[dict, str]:
    url = f"{base_url}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "temperature": 0.35,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    try:
        with httpx.Client(timeout=90.0) as client:
            resp = client.post(url, headers=headers, json=payload)
        if resp.status_code == 401:
            raise AIProviderUnavailableError("Invalid OPENAI_API_KEY.", status_code=401)
        if resp.status_code == 429:
            raise AIProviderUnavailableError("OpenAI quota/rate limit exceeded.", status_code=429)
        if resp.status_code == 404:
            raise AIProviderUnavailableError(f"OpenAI model '{model}' not found.", status_code=400)
        if resp.status_code >= 400:
            raise AIProviderUnavailableError(
                f"OpenAI API error ({resp.status_code}): {_scrub_secret(resp.text[:260], api_key)}",
                status_code=502,
            )
        data = resp.json()
        raw_text = data["choices"][0]["message"]["content"]
        return _extract_json_block(raw_text), f"openai:{model}"
    except AIProviderUnavailableError:
        raise
    except httpx.HTTPError as exc:
        raise AIProviderUnavailableError(
            f"Network error while reaching OpenAI API: {_scrub_secret(str(exc), api_key)}",
            status_code=503,
        ) from exc
    except Exception as exc:
        raise AIProviderUnavailableError(
            f"OpenAI response parsing failed: {_scrub_secret(str(exc), api_key)}",
            status_code=502,
        ) from exc


def _call_llm_json(
    system_prompt: str,
    user_prompt: str,
    response_schema=None,
) -> tuple[dict, str]:
    status_info = get_ai_provider_status()
    if not status_info["configured"]:
        raise AIProviderUnavailableError(status_info["message"], status_code=503)

    _pref, gemini_key, gemini_model, openai_key, openai_url, openai_model = (
        _read_runtime_ai_env()
    )
    if status_info["active_provider"] == "gemini":
        return _call_gemini_sdk(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            api_key=gemini_key,
            model=gemini_model,
            response_schema=response_schema,
        )
    return _call_openai_compat(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        api_key=openai_key,
        base_url=openai_url,
        model=openai_model,
    )


def _build_syllabus_context(syllabus_dict: dict, max_chars: int = 12000) -> str:
    group_label = f" | Group: {syllabus_dict.get('group_name')}" if syllabus_dict.get("group_name") else ""
    lines = [
        f"Board: {syllabus_dict.get('board_name')}",
        f"Class: {syllabus_dict.get('class_name')}{group_label} | Medium: {syllabus_dict.get('medium')} | Subject: {syllabus_dict.get('subject')}",
        f"Academic Year: {syllabus_dict.get('academic_year')}",
        "Units & Chapters (ONLY use these):",
    ]
    total_len = sum(len(l) + 1 for l in lines)
    units = syllabus_dict.get("units") or []
    if units:
        for u in units:
            u_line = f"- Unit {u.get('unit_number')}: {u.get('unit_name')}"
            if total_len + len(u_line) > max_chars:
                lines.append("... (remaining syllabus omitted to stay within context window)")
                break
            lines.append(u_line)
            total_len += len(u_line) + 1
            for c in (u.get("chapters") or [])[:40]:
                topics = ", ".join((c.get("topics") or [])[:8])
                suffix = f" [Topics: {topics}]" if topics else ""
                c_line = f"  * Chapter {c.get('chapter_number') or ''}: {c.get('chapter_name')}{suffix}"
                if total_len + len(c_line) > max_chars:
                    break
                lines.append(c_line)
                total_len += len(c_line) + 1
    else:
        raw = (syllabus_dict.get("raw_text") or "")[:4000]
        lines.append(raw)
    return "\n".join(lines)


SYSTEM_PROMPT = (
    "You are an academic question paper setter assistant. "
    "Generate original practice/examination questions strictly grounded in the provided syllabus ONLY. "
    "RULES:\n"
    "1. NEVER invent syllabus units, chapters, or topics not listed in the provided syllabus.\n"
    "2. NEVER claim these questions are official Board examination questions.\n"
    "3. Match the exact requested sections, question count, marks per question, question types, "
    "unit/chapter weightage, difficulty levels, and internal OR choices.\n"
    "4. Respect the exact configured maximum marks total. Internal OR alternatives do NOT add extra marks.\n"
    "5. Avoid repeating questions.\n"
    "6. For MCQ questions, include exactly 4 options labeled A), B), C), D).\n"
    "7. Respond ONLY with valid JSON matching the requested schema."
)


def generate_paper_questions_ai(
    syllabus_dict: dict,
    sections: list[dict],
    difficulty_distribution: Optional[dict] = None,
    unit_weightage: Optional[list[dict]] = None,
    chapter_weightage: Optional[list[dict]] = None,
    max_marks: Optional[int] = None,
) -> tuple[list[dict], str]:
    """
    Generate structured questions for each section using Google Gemini (primary) or OpenAI.
    Returns (list of section payloads with generated questions, provider_label).
    """
    diff = difficulty_distribution or {"Easy": 30, "Medium": 50, "Difficult": 20}
    syl_ctx = _build_syllabus_context(syllabus_dict)
    total_marks = max_marks or sum(
        int(s["num_questions"]) * int(s["marks_per_question"]) for s in sections
    )

    section_specs = []
    for idx, s in enumerate(sections, start=1):
        section_specs.append(
            {
                "section_index": idx,
                "section_name": s["section_name"],
                "question_type": s["question_type"],
                "num_questions": int(s["num_questions"]),
                "marks_per_question": int(s["marks_per_question"]),
                "section_total_marks": int(s["num_questions"]) * int(s["marks_per_question"]),
                "allow_internal_or": bool(s.get("allow_internal_or", False)),
            }
        )

    user_prompt = (
        f"{syl_ctx}\n\n"
        f"Maximum Marks: {total_marks}\n"
        f"Target Difficulty Distribution: Easy {diff.get('Easy', 30)}%, "
        f"Medium {diff.get('Medium', 50)}%, Difficult {diff.get('Difficult', 20)}%.\n"
        f"Unit-wise Weightage: {json.dumps(unit_weightage or [])}\n"
        f"Chapter-wise Weightage: {json.dumps(chapter_weightage or [])}\n\n"
        f"Sections to generate:\n{json.dumps(section_specs, indent=2)}\n\n"
        "Return JSON in this exact format:\n"
        "{\n"
        '  "sections": [\n'
        "    {\n"
        '      "section_index": 1,\n'
        '      "questions": [\n'
        "        {\n"
        '          "question_text": "...",\n'
        '          "options": [{"label": "A)", "text": "..."}, {"label": "B)", "text": "..."}, {"label": "C)", "text": "..."}, {"label": "D)", "text": "..."}],\n'
        '          "or_alternative_text": null,\n'
        '          "difficulty": "Easy",\n'
        '          "unit_name": "exact unit name from syllabus",\n'
        '          "chapter_name": "exact chapter name from syllabus",\n'
        '          "topic_name": "topic from syllabus"\n'
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ]\n"
        "}\n"
        "Only populate 'options' for MCQ questions; for non-MCQ use []. "
        "Populate 'or_alternative_text' ONLY when allow_internal_or is true, with an equivalent-marks alternative question."
    )

    parsed, provider_label = _call_llm_json(
        SYSTEM_PROMPT,
        user_prompt,
        response_schema=_GeneratedPaperSchema,
    )
    out_sections = parsed.get("sections")
    if not isinstance(out_sections, list) or not out_sections:
        raise AIProviderUnavailableError(
            "AI returned an unexpected structure (missing sections). Please retry.",
            status_code=502,
        )
    return out_sections, provider_label


def regenerate_single_question_ai(
    syllabus_dict: dict,
    question_type: str,
    marks: int,
    difficulty: str,
    allow_internal_or: bool,
    unit_name: Optional[str] = None,
    chapter_name: Optional[str] = None,
    avoid_texts: Optional[list[str]] = None,
) -> tuple[dict, str]:
    syl_ctx = _build_syllabus_context(syllabus_dict)
    avoid_block = "\n".join(f"- {t[:180]}" for t in (avoid_texts or [])[:20])
    user_prompt = (
        f"{syl_ctx}\n\n"
        f"Generate ONE replacement question with:\n"
        f"- Question Type: {question_type}\n"
        f"- Marks: {marks}\n"
        f"- Difficulty: {difficulty}\n"
        f"- Preferred Unit: {unit_name or 'Any from syllabus'}\n"
        f"- Preferred Chapter: {chapter_name or 'Any from syllabus'}\n"
        f"- Include Internal OR alternative: {allow_internal_or}\n"
        f"Avoid repeating these existing questions:\n{avoid_block or '(none)'}\n\n"
        "Return JSON:\n"
        "{\n"
        '  "question_text": "...",\n'
        '  "options": [],\n'
        '  "or_alternative_text": null,\n'
        '  "difficulty": "Medium",\n'
        '  "unit_name": "...",\n'
        '  "chapter_name": "...",\n'
        '  "topic_name": "..."\n'
        "}"
    )
    parsed, provider_label = _call_llm_json(
        SYSTEM_PROMPT,
        user_prompt,
        response_schema=_GeneratedQuestionItem,
    )
    if not parsed.get("question_text"):
        raise AIProviderUnavailableError(
            "AI response did not include question_text.",
            status_code=502,
        )
    return parsed, provider_label


def generate_paper_from_previous_papers_ai(
    previous_papers_summary: str,
    syllabus_dict: dict,
    sections: list[dict],
    difficulty_distribution: Optional[dict] = None,
    unit_weightage: Optional[list[dict]] = None,
    chapter_weightage: Optional[list[dict]] = None,
    max_marks: Optional[int] = None,
) -> tuple[list[dict], str]:
    """
    Option 1 (Modified): Analyze selected previous question papers' patterns, question types,
    marks distribution, difficulty, and repeated concepts — then generate a COMPLETELY NEW
    question paper strictly grounded in the selected syllabus and following the saved blueprint.
    """
    diff = difficulty_distribution or {"Easy": 30, "Medium": 50, "Difficult": 20}
    syl_ctx = _build_syllabus_context(syllabus_dict)
    total_marks = max_marks or sum(
        int(s["num_questions"]) * int(s["marks_per_question"]) for s in sections
    )

    section_specs = [
        {
            "section_index": idx,
            "section_name": s["section_name"],
            "question_type": s["question_type"],
            "num_questions": int(s["num_questions"]),
            "marks_per_question": int(s["marks_per_question"]),
            "section_total_marks": int(s["num_questions"]) * int(s["marks_per_question"]),
            "allow_internal_or": bool(s.get("allow_internal_or", False)),
        }
        for idx, s in enumerate(sections, start=1)
    ]

    user_prompt = (
        "TASK: Analyze the selected PREVIOUS QUESTION PAPERS below to understand examination "
        "patterns, question styles, marks distribution, difficulty level, and important concepts. "
        "Then generate a COMPLETELY NEW question paper.\n\n"
        "STRICT RULES:\n"
        "1. DO NOT copy any previous question verbatim.\n"
        "2. DO NOT simply rearrange old questions.\n"
        "3. Generate ORIGINAL, fresh questions inspired by the exam pattern & rigor.\n"
        "4. Stay STRICTLY inside the selected Syllabus units/chapters/topics.\n"
        "5. Follow the selected Blueprint EXACTLY (sections, counts, marks, internal OR).\n"
        "6. Avoid repeating questions inside the paper.\n"
        "7. For MCQs, provide 4 options labeled A), B), C), D).\n\n"
        f"=== PREVIOUS QUESTION PAPERS (FOR PATTERN ANALYSIS ONLY) ===\n"
        f"{previous_papers_summary[:8000]}\n\n"
        f"=== SELECTED SYLLABUS (ACADEMIC CONTENT SOURCE) ===\n"
        f"{syl_ctx}\n\n"
        f"=== SELECTED BLUEPRINT (MASTER STRUCTURE) ===\n"
        f"Maximum Marks: {total_marks}\n"
        f"Target Difficulty: Easy {diff.get('Easy', 30)}%, Medium {diff.get('Medium', 50)}%, Difficult {diff.get('Difficult', 20)}%\n"
        f"Unit-wise Weightage: {json.dumps(unit_weightage or [])}\n"
        f"Chapter-wise Weightage: {json.dumps(chapter_weightage or [])}\n"
        f"Sections:\n{json.dumps(section_specs, indent=2)}\n\n"
        "Return JSON in this exact format:\n"
        '{"sections": [{"section_index": 1, "questions": ['
        '{"question_text": "...", "options": [], "or_alternative_text": null, '
        '"difficulty": "Medium", "unit_name": "...", "chapter_name": "...", "topic_name": "..."}]}]}'
    )

    parsed, provider_label = _call_llm_json(
        SYSTEM_PROMPT,
        user_prompt,
        response_schema=_GeneratedPaperSchema,
    )
    out_sections = parsed.get("sections")
    if not isinstance(out_sections, list) or not out_sections:
        raise AIProviderUnavailableError(
            "AI returned an unexpected structure while generating from previous papers.",
            status_code=502,
        )
    return out_sections, provider_label
