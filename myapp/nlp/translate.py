
from deep_translator import GoogleTranslator

def translate_to_hindi(text: str) -> str:
    """
    Input: English text
    Output: Hindi translation using Google Translate
    """
    try:
        hindi_text = GoogleTranslator(source='en', target='hi').translate(text)
        return hindi_text
    except Exception:
        # Agar translation fail ho jaye, original text return ho
        return text
