import asyncio
import os
from unittest.mock import MagicMock, patch

import httpx

from app.main import app
from app.services import ai_question_generator as ai_gen


def test_missing_and_placeholder_api_key_handling(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(ai_gen, "GEMINI_API_KEY", "")
    monkeypatch.setattr(ai_gen, "OPENAI_API_KEY", "")
    monkeypatch.setenv("AI_PROVIDER", "gemini")

    status_missing = ai_gen.get_ai_provider_status()
    assert status_missing["configured"] is False
    assert status_missing["primary_provider"] == "gemini"
    assert "not configured" in status_missing["message"].lower()

    # Placeholder value must be treated as unconfigured (never sent to Gemini)
    monkeypatch.setenv("GEMINI_API_KEY", "your_api_key_here")
    status_placeholder = ai_gen.get_ai_provider_status()
    assert status_placeholder["configured"] is False
    assert "placeholder" in status_placeholder["message"].lower()


def test_gemini_error_classification_and_secret_scrubbing():
    fake_secret = "AIzaSyFAKE_SECRET_DO_NOT_LEAK_12345"

    err_invalid = ai_gen._classify_gemini_error(
        Exception(f"401 API_KEY_INVALID for key={fake_secret}"), "gemini-3.5-flash-lite", fake_secret
    )
    assert err_invalid.status_code == 401
    assert fake_secret not in str(err_invalid)
    assert "invalid" in str(err_invalid).lower()

    err_quota = ai_gen._classify_gemini_error(
        Exception("429 RESOURCE_EXHAUSTED quota exceeded"), "gemini-3.5-flash-lite", fake_secret
    )
    assert err_quota.status_code == 429
    assert "quota" in str(err_quota).lower()

    err_model = ai_gen._classify_gemini_error(
        Exception("404 model not found"), "bad-model", fake_secret
    )
    assert err_model.status_code == 400
    assert "bad-model" in str(err_model)

    err_net = ai_gen._classify_gemini_error(
        Exception("Connection timed out reaching endpoint"), "gemini-3.5-flash-lite", fake_secret
    )
    assert err_net.status_code == 503
    assert "network" in str(err_net).lower()


def test_gemini_sdk_structured_payload_includes_full_blueprint(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyTEST_KEY_FOR_MOCK_ONLY_99999")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setenv("AI_PROVIDER", "gemini")

    captured = {}

    class FakeParsed:
        def model_dump(self):
            return {
                "sections": [
                    {
                        "section_index": 1,
                        "questions": [
                            {
                                "question_text": "Solve x^2 - 9 = 0.",
                                "options": [],
                                "or_alternative_text": "Find roots of x^2 - 5x + 6 = 0.",
                                "difficulty": "Easy",
                                "unit_name": "Algebra",
                                "chapter_name": "Quadratic Equations",
                                "topic_name": "Roots",
                            }
                        ],
                    }
                ]
            }

    mock_response = MagicMock()
    mock_response.text = "{}"
    mock_response.parsed = FakeParsed()

    mock_client = MagicMock()

    def _fake_generate(model, contents, config):
        captured["model"] = model
        captured["contents"] = contents
        captured["config"] = config
        return mock_response

    mock_client.models.generate_content.side_effect = _fake_generate

    with patch("google.genai.Client", return_value=mock_client):
        sections, provider_label = ai_gen.generate_paper_questions_ai(
            syllabus_dict={
                "board_name": "Tamil Nadu State Board (Samacheer Kalvi)",
                "class_name": "Class 10",
                "medium": "English",
                "subject": "Mathematics",
                "academic_year": "2025-2026",
                "units": [
                    {
                        "unit_number": "1",
                        "unit_name": "Algebra",
                        "chapters": [
                            {
                                "chapter_number": "1",
                                "chapter_name": "Quadratic Equations",
                                "topics": ["Roots", "Discriminant"],
                            }
                        ],
                    }
                ],
            },
            sections=[
                {
                    "section_name": "PART - I",
                    "question_type": "Short Answer",
                    "num_questions": 1,
                    "marks_per_question": 5,
                    "allow_internal_or": True,
                }
            ],
            difficulty_distribution={"Easy": 40, "Medium": 40, "Difficult": 20},
            unit_weightage=[{"unit_number": "1", "unit_name": "Algebra", "marks": 5}],
            chapter_weightage=[{"chapter_name": "Quadratic Equations", "unit_name": "Algebra", "marks": 5, "num_questions": 1}],
            max_marks=5,
        )

    assert provider_label == "gemini:gemini-3.5-flash-lite"
    assert captured["model"] == "gemini-3.5-flash-lite"
    assert "Quadratic Equations" in captured["contents"]
    assert "Unit-wise Weightage" in captured["contents"]
    assert "Chapter-wise Weightage" in captured["contents"]
    assert "Easy 40%" in captured["contents"]
    assert "allow_internal_or" in captured["contents"]
    assert sections[0]["questions"][0]["question_text"] == "Solve x^2 - 9 = 0."
    # Never expose key in status output
    status_out = ai_gen.get_ai_provider_status()
    assert status_out["configured"] is True
    assert status_out["active_provider"] == "gemini"
    assert "AIzaSy" not in str(status_out)
