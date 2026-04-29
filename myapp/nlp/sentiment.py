import re
from typing import Tuple

try:
    from textblob import TextBlob
except Exception:  # pragma: no cover - fallback path
    TextBlob = None

POSITIVE_WORDS = {
    "good", "great", "excellent", "awesome", "amazing", "helpful", "clear", "love",
    "liked", "best", "fast", "friendly", "easy", "supportive", "smooth", "useful",
    "satisfied", "happy", "fantastic", "nice", "improved",
}

NEGATIVE_WORDS = {
    "bad", "poor", "worst", "slow", "confusing", "late", "hard", "difficult", "bug",
    "issue", "problem", "boring", "rude", "unhappy", "disappointed", "delay",
    "frustrating", "unclear", "missing", "broken",
}

NEGATION_WORDS = {"not", "never", "no", "hardly", "rarely"}


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _lexicon_polarity(text: str) -> float:
    tokens = re.findall(r"[a-z']+", text.lower())
    if not tokens:
        return 0.0

    score = 0.0
    for idx, token in enumerate(tokens):
        prev_token = tokens[idx - 1] if idx > 0 else ""
        is_negated = prev_token in NEGATION_WORDS

        if token in POSITIVE_WORDS:
            score += -1.0 if is_negated else 1.0
        elif token in NEGATIVE_WORDS:
            score += 1.0 if is_negated else -1.0

    normalized = score / max(len(tokens), 1)
    return max(min(normalized * 3.5, 1.0), -1.0)


def analyze_sentiment(text: str) -> Tuple[str, float]:
    clean_text = _normalize_text(text)
    if not clean_text:
        return "Neutral", 0.0

    polarity = 0.0
    if TextBlob is not None:
        try:
            polarity = float(TextBlob(clean_text).sentiment.polarity)
        except Exception:
            polarity = 0.0

    if abs(polarity) < 0.05:
        polarity = _lexicon_polarity(clean_text)

    if polarity >= 0.2:
        sentiment = "Positive"
    elif polarity <= -0.2:
        sentiment = "Negative"
    else:
        sentiment = "Neutral"

    return sentiment, round(float(polarity), 4)
