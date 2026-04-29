import re
from collections import Counter, defaultdict
from typing import Dict, List, Tuple

from django.db.models import Count

from myapp.models import Course, Feedback, Student


DEFAULT_COURSES = {
    "python_full_stack": {
        "name": "Python Full Stack",
        "keywords": {
            "python", "django", "api", "backend", "fullstack", "full", "stack", "web",
            "rest", "html", "css", "javascript",
        },
    },
    "java_full_stack": {
        "name": "Java Full Stack",
        "keywords": {
            "java", "spring", "springboot", "backend", "fullstack", "full", "stack", "web",
            "api", "react", "mysql",
        },
    },
    "mern_stack": {
        "name": "MERN Stack",
        "keywords": {
            "mern", "mongodb", "express", "react", "node", "nodejs", "javascript",
            "frontend", "backend", "web",
        },
    },
    "aiml": {
        "name": "AI / ML",
        "keywords": {
            "ai", "ml", "machine", "learning", "deep", "dl", "model", "nlp", "data",
            "vision", "python",
        },
    },
    "data_science": {
        "name": "Data Science",
        "keywords": {
            "data", "analytics", "analysis", "statistics", "visualization", "python",
            "ml", "machine", "learning", "sql", "business",
        },
    },
}

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "about", "your", "you",
    "are", "was", "were", "have", "has", "had", "can", "should", "would", "could", "want",
    "need", "help", "please", "course", "courses", "learn", "learning", "to", "of", "in",
    "on", "at", "is", "it", "be", "as", "or", "a", "an", "i", "me", "my",
}


def _tokenize(text: str) -> List[str]:
    tokens = re.findall(r"[a-zA-Z0-9]+", (text or "").lower())
    return [t for t in tokens if len(t) > 1 and t not in STOPWORDS]


def _course_profiles() -> Dict[str, Dict[str, object]]:
    profiles: Dict[str, Dict[str, object]] = {}

    db_courses = list(Course.objects.filter(is_active=True).values("code", "name"))
    if db_courses:
        for row in db_courses:
            code = (row["code"] or "").strip()
            name = (row["name"] or code).strip()
            default_keywords = DEFAULT_COURSES.get(code, {}).get("keywords", set())
            name_keywords = set(_tokenize(name))
            profiles[code] = {
                "code": code,
                "name": name,
                "keywords": set(default_keywords) | name_keywords,
            }
        return profiles

    for code, meta in DEFAULT_COURSES.items():
        profiles[code] = {
            "code": code,
            "name": meta["name"],
            "keywords": set(meta["keywords"]),
        }
    return profiles


def _collaborative_signals(profiles: Dict[str, Dict[str, object]]) -> Dict[str, float]:
    enrollment_count = defaultdict(int)
    for row in Student.objects.values("selected_course").annotate(total=Count("id")):
        code = (row.get("selected_course") or "").strip()
        enrollment_count[code] = row.get("total") or 0

    feedback_stats: Dict[str, Dict[str, float]] = defaultdict(lambda: {"total": 0.0, "positive": 0.0, "rating_sum": 0.0})
    for fb in Feedback.objects.exclude(course_code__exact="").values("course_code", "sentiment", "rating"):
        code = (fb.get("course_code") or "").strip()
        if not code:
            continue
        feedback_stats[code]["total"] += 1
        feedback_stats[code]["rating_sum"] += float(fb.get("rating") or 0)
        if (fb.get("sentiment") or "").lower() == "positive":
            feedback_stats[code]["positive"] += 1

    max_enrollment = max(enrollment_count.values(), default=1)
    scores: Dict[str, float] = {}
    for code in profiles.keys():
        enroll_norm = float(enrollment_count.get(code, 0)) / float(max_enrollment or 1)
        total_fb = feedback_stats[code]["total"]
        avg_rating_norm = ((feedback_stats[code]["rating_sum"] / total_fb) / 5.0) if total_fb else 0.0
        positive_ratio = (feedback_stats[code]["positive"] / total_fb) if total_fb else 0.0
        scores[code] = (0.5 * enroll_norm) + (0.3 * avg_rating_norm) + (0.2 * positive_ratio)
    return scores


def _user_history_text(email: str) -> str:
    if not email:
        return ""

    parts: List[str] = []
    student = Student.objects.filter(email__iexact=email).values("selected_course", "status").first()
    if student:
        parts.append(student.get("selected_course") or "")
        parts.append(student.get("status") or "")

    feedbacks = (
        Feedback.objects.filter(student_email__iexact=email)
        .values_list("subject", "feedback_text")
        .order_by("-created_at")[:8]
    )
    for subject, text in feedbacks:
        parts.append(subject or "")
        parts.append(text or "")

    return " ".join(parts)


def recommend_courses(interests: str, query_history: str, user_email: str = "", top_k: int = 3) -> Dict[str, object]:
    profiles = _course_profiles()
    collab_scores = _collaborative_signals(profiles)

    user_text = " ".join([interests or "", query_history or "", _user_history_text(user_email or "")]).strip()
    user_tokens = _tokenize(user_text)
    token_counter = Counter(user_tokens)
    unique_tokens = set(user_tokens)

    scored: List[Tuple[float, Dict[str, object]]] = []
    for code, meta in profiles.items():
        keywords = set(meta["keywords"])
        overlap = keywords.intersection(unique_tokens)
        content_hits = sum(token_counter.get(t, 0) for t in overlap)
        content_score = min(content_hits / 6.0, 1.0)
        collab_score = collab_scores.get(code, 0.0)
        final_score = (0.65 * content_score) + (0.35 * collab_score)

        reasons = []
        if overlap:
            reasons.append(f"Matched interests/query keywords: {', '.join(sorted(list(overlap))[:4])}")
        if collab_score > 0.3:
            reasons.append("Strong outcome signal from enrollment and feedback trends")
        if not reasons:
            reasons.append("Good baseline match based on current learning demand")

        scored.append(
            (
                final_score,
                {
                    "code": code,
                    "name": meta["name"],
                    "score": round(final_score * 100, 2),
                    "content_score": round(content_score * 100, 2),
                    "collab_score": round(collab_score * 100, 2),
                    "reasons": reasons,
                },
            )
        )

    scored.sort(key=lambda item: item[0], reverse=True)
    top_recommendations = [item[1] for item in scored[:max(1, top_k)]]

    return {
        "recommendations": top_recommendations,
        "user_tokens_count": len(unique_tokens),
        "model_note": "Hybrid weighted recommender (content + collaborative signals)",
    }
