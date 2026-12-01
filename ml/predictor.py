"""
Runtime ML prediction helper, 4-level priority triage, and TF-IDF duplicate detection.
Loads the joblib vectorizer and classifier once and caches them in memory.
"""

import re
import string
from functools import lru_cache
from pathlib import Path

import joblib
from django.conf import settings
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from sklearn.metrics.pairwise import cosine_similarity

ARTIFACTS_DIR = Path(__file__).resolve().parent / 'artifacts'
VECTORIZER_PATH = ARTIFACTS_DIR / 'vectorizer.joblib'
CLASSIFIER_PATH = ARTIFACTS_DIR / 'classifier.joblib'

URGENT_KEYWORDS = {
    'fire', 'accident', 'accidents', 'sparking', 'live', 'collapse', 'collapsed',
    'emergency', 'life', 'electrocution', 'poisoning', 'sinkhole', 'flooding', 'burst',
}

HIGH_PRIORITY_KEYWORDS = {
    'urgent', 'danger', 'dangerous', 'days', 'week', 'weeks', 'child', 'children',
    'threat', 'dengue', 'malaria', 'critical', 'sewage', 'contaminated', 'theft', 'harassment',
}

MEDIUM_PRIORITY_KEYWORDS = {
    'broken', 'damaged', 'leaking', 'clogged', 'overflowing', 'frequent', 'outage',
    'delay', 'delayed', 'dirty', 'smell', 'foul', 'pothole', 'potholes', 'nuisance',
    'shortage', 'unsafe', 'jammed', 'missing',
}


def clean_text(text: str) -> str:
    if not isinstance(text, str):
        return ''
    text = text.lower()
    text = text.translate(str.maketrans('', '', string.punctuation))
    text = re.sub(r'\d+', ' ', text)
    tokens = [tok for tok in text.split() if tok not in ENGLISH_STOP_WORDS and len(tok) > 1]
    return ' '.join(tokens)


@lru_cache(maxsize=1)
def _load_artifacts():
    if not VECTORIZER_PATH.exists() or not CLASSIFIER_PATH.exists():
        return None, None
    vectorizer = joblib.load(VECTORIZER_PATH)
    classifier = joblib.load(CLASSIFIER_PATH)
    return vectorizer, classifier


def determine_priority(title: str, description: str) -> str:
    """Rule-based keyword triage returning Low, Medium, High, or Urgent."""
    combined = f"{title} {description}".lower()
    if 'no water for days' in combined or 'no power for days' in combined:
        return 'Urgent'
    tokens = set(re.findall(r'[a-z]+', combined))
    if tokens & URGENT_KEYWORDS:
        return 'Urgent'
    if tokens & HIGH_PRIORITY_KEYWORDS:
        return 'High'
    if tokens & MEDIUM_PRIORITY_KEYWORDS:
        return 'Medium'
    return 'Low'


def predict_grievance(title: str, description: str) -> dict:
    """
    Predict category and priority for a complaint.
    Returns:
        {
            'category': str | None,
            'confidence': float,
            'priority': str,
            'is_unclassified': bool,
        }
    """
    priority = determine_priority(title, description)
    cleaned = clean_text(f"{title} {description}")
    if not cleaned:
        return {
            'category': None,
            'confidence': 0.0,
            'priority': priority,
            'is_unclassified': True,
        }

    vectorizer, classifier = _load_artifacts()
    if vectorizer is None or classifier is None:
        return {
            'category': None,
            'confidence': 0.0,
            'priority': priority,
            'is_unclassified': True,
        }

    vec = vectorizer.transform([cleaned])
    if vec.nnz == 0:
        return {
            'category': None,
            'confidence': 0.0,
            'priority': priority,
            'is_unclassified': True,
        }

    probs = classifier.predict_proba(vec)[0]
    best_idx = int(probs.argmax())
    confidence = float(probs[best_idx])
    predicted_category = str(classifier.classes_[best_idx])
    threshold = getattr(settings, 'ML_CONFIDENCE_THRESHOLD', 0.50)

    is_unclassified = confidence < threshold
    return {
        'category': None if is_unclassified else predicted_category,
        'confidence': round(confidence, 4),
        'priority': priority,
        'is_unclassified': is_unclassified,
    }


def find_similar_complaint(new_text: str, existing_pairs: list[tuple[int, str]], threshold: float = 0.65):
    """
    Given new_text and a list of (complaint_id, combined_text), return the most
    similar complaint_id if cosine similarity >= threshold, else None.
    """
    if not existing_pairs:
        return None
    vectorizer, _ = _load_artifacts()
    if vectorizer is None:
        return None
    cleaned_new = clean_text(new_text)
    if not cleaned_new:
        return None

    ids = [cid for cid, _ in existing_pairs]
    texts = [clean_text(t) for _, t in existing_pairs]
    mat = vectorizer.transform([cleaned_new] + texts)
    sims = cosine_similarity(mat[0:1], mat[1:]).flatten()
    best_idx = int(sims.argmax())
    if float(sims[best_idx]) >= threshold:
        return ids[best_idx], round(float(sims[best_idx]), 2)
    return None
