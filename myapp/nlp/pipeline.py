from .translate import translate_to_hindi
from .time_extract import extract_time

def process_announcement(text):
    return {
        "english": text,
        "hindi": translate_to_hindi(text),
        "time": extract_time(text)
    }
