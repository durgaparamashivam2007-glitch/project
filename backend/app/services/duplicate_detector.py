import re
from difflib import SequenceMatcher

EXACT_THRESHOLD = 0.96
SIMILAR_THRESHOLD = 0.55

_STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "what", "which",
    "into", "your", "are", "was", "were", "has", "have", "find", "state",
}


def normalize_question_text(text: str) -> str:
    """Lowercase, strip punctuation/extra spaces for reliable duplicate comparison."""
    lowered = (text or "").lower()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", lowered)
    return re.sub(r"\s+", " ", cleaned).strip()


def _token_set(norm_text: str) -> set[str]:
    tokens = {t for t in norm_text.split() if len(t) > 1 and t not in _STOP_WORDS}
    if not tokens:
        tokens = set(norm_text.split())
    return tokens


def compute_question_similarity(text_a: str, text_b: str) -> tuple[float, str | None]:
    """
    Compare two question strings using normalized sequence similarity and token Jaccard overlap.
    Returns (similarity_score in [0, 1], match_type: 'Exact' | 'Similar' | None).
    """
    norm_a = normalize_question_text(text_a)
    norm_b = normalize_question_text(text_b)

    if not norm_a or not norm_b:
        return 0.0, None

    if norm_a == norm_b:
        return 1.0, "Exact"

    seq_ratio = SequenceMatcher(None, norm_a, norm_b).ratio()

    tokens_a = _token_set(norm_a)
    tokens_b = _token_set(norm_b)
    if tokens_a and tokens_b:
        jaccard = len(tokens_a & tokens_b) / len(tokens_a | tokens_b)
    else:
        jaccard = 0.0

    # Blend character sequence ratio with token overlap so reordered words are caught
    score = round(max(seq_ratio, 0.55 * seq_ratio + 0.45 * jaccard), 4)

    if score >= EXACT_THRESHOLD:
        return score, "Exact"
    if score >= SIMILAR_THRESHOLD:
        return score, "Similar"
    return score, None
