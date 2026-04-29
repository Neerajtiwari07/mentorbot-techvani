import re


MAX_QUERY_LENGTH = 500


def _normalize_query(raw_query):
    query = (raw_query or "").strip()
    query = re.sub(r"\s+", " ", query)
    return query[:MAX_QUERY_LENGTH]


def process_chatbot_query(raw_query, nlp_engine):
    query = _normalize_query(raw_query)
    if not query:
        return {
            "ok": False,
            "error": "Please enter a question before sending.",
        }

    try:
        reply = nlp_engine(query)
    except Exception:
        return {
            "ok": False,
            "error": "Unable to process your query right now. Please try again.",
        }

    return {
        "ok": True,
        "query": query,
        "reply": reply,
    }
