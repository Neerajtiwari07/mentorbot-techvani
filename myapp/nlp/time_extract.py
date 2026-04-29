import re

def extract_time(text):
    match = re.search(r'\b\d{1,2}(:\d{2})?\s?(AM|PM|am|pm)\b', text)
    if match:
        return match.group()
    return "Not Mentioned"
