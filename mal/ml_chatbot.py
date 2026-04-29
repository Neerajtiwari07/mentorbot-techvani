import joblib
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

model = None
vectorizer = None


def _ensure_models_loaded():
    global model, vectorizer
    if model is None or vectorizer is None:
        model = joblib.load(os.path.join(BASE_DIR, "chatbot_model.pkl"))
        vectorizer = joblib.load(os.path.join(BASE_DIR, "vectorizer.pkl"))

def ml_chat_response(user_input):
    _ensure_models_loaded()
    input_vec = vectorizer.transform([user_input])
    prediction = model.predict(input_vec)
    return prediction[0]
