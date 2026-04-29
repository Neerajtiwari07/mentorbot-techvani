import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
import joblib
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Load CSV
data = pd.read_csv(os.path.join(BASE_DIR, "qamal.csv"))

X = data["question"]
y = data["answer"]

# Vectorization
vectorizer = TfidfVectorizer()
X_vec = vectorizer.fit_transform(X)

# Model
model = LogisticRegression(max_iter=1000)
model.fit(X_vec, y)

# Save
joblib.dump(model, os.path.join(BASE_DIR, "chatbot_model.pkl"))
joblib.dump(vectorizer, os.path.join(BASE_DIR, "vectorizer.pkl"))

print(" ML model trained successfully")
