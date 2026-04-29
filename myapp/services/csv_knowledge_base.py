import csv
import os
import re
from typing import Dict, List, Optional

from django.conf import settings


KB_FILE_PATH = os.path.join(settings.BASE_DIR, "myapp", "data", "company_knowledge_base.csv")

_KB_CACHE: List[Dict[str, str]] = []
_KB_MTIME: Optional[float] = None


def _normalize_text(text: str) -> str:
    cleaned = (text or "").strip().lower()
    return re.sub(r"\s+", " ", cleaned)


def _load_kb_data() -> List[Dict[str, str]]:
    global _KB_CACHE, _KB_MTIME

    try:
        mtime = os.path.getmtime(KB_FILE_PATH)
    except OSError:
        _KB_CACHE = []
        _KB_MTIME = None
        return _KB_CACHE

    if _KB_CACHE and _KB_MTIME == mtime:
        return _KB_CACHE

    rows: List[Dict[str, str]] = []
    with open(KB_FILE_PATH, newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        for row in reader:
            rows.append(
                {
                    "category": (row.get("category") or "").strip(),
                    "topic": (row.get("topic") or "").strip(),
                    "keywords": (row.get("keywords") or "").strip(),
                    "answer": (row.get("answer") or "").strip(),
                }
            )

    _KB_CACHE = rows
    _KB_MTIME = mtime
    return _KB_CACHE


def get_csv_kb_answer(query: str) -> Optional[str]:
    user_query = _normalize_text(query)
    if not user_query:
        return None

    best_answer = None
    best_score = 0

    for row in _load_kb_data():
        if not row["answer"]:
            continue

        score = 0
        topic = _normalize_text(row["topic"])
        category = _normalize_text(row["category"])
        keywords = [_normalize_text(k) for k in row["keywords"].split("|") if k.strip()]

        if topic and topic in user_query:
            score += 4

        if category and category in user_query:
            score += 2

        for keyword in keywords:
            if keyword and keyword in user_query:
                score += 3

        if score > best_score:
            best_score = score
            best_answer = row["answer"]

    return best_answer if best_score > 0 else None


def get_csv_kb_rows() -> List[Dict[str, str]]:
    return _load_kb_data()
