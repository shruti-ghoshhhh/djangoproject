"""
Train and compare text classification models (Logistic Regression, Linear SVM,
Multinomial Naive Bayes) using TF-IDF on grievances_dataset.csv.
Saves the best/planned Logistic Regression model + vectorizer with joblib,
and exports evaluation metrics and a confusion matrix image.
"""

import json
import re
import string
from pathlib import Path

import joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC

BASE_ML_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_ML_DIR / 'grievances_dataset.csv'
ARTIFACTS_DIR = BASE_ML_DIR / 'artifacts'


def clean_text(text: str) -> str:
    """Lowercase, remove punctuation/digits, and strip English stopwords."""
    if not isinstance(text, str):
        return ''
    text = text.lower()
    text = text.translate(str.maketrans('', '', string.punctuation))
    text = re.sub(r'\d+', ' ', text)
    tokens = [tok for tok in text.split() if tok not in ENGLISH_STOP_WORDS and len(tok) > 1]
    return ' '.join(tokens)


def train_and_evaluate():
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(DATASET_PATH)
    df['clean_text'] = df['text'].apply(clean_text)

    X_train, X_test, y_train, y_test = train_test_split(
        df['clean_text'],
        df['category'],
        test_size=0.20,
        random_state=42,
        stratify=df['category'],
    )

    vectorizer = TfidfVectorizer(ngram_range=(1, 2), max_features=5000)
    X_train_vec = vectorizer.fit_transform(X_train)
    X_test_vec = vectorizer.transform(X_test)

    models = {
        'LogisticRegression': LogisticRegression(max_iter=1000, C=2.0, random_state=42),
        'LinearSVC': LinearSVC(random_state=42),
        'MultinomialNB': MultinomialNB(),
    }

    comparison = {}
    for name, clf in models.items():
        clf.fit(X_train_vec, y_train)
        preds = clf.predict(X_test_vec)
        acc = accuracy_score(y_test, preds)
        prec, rec, f1, _ = precision_recall_fscore_support(y_test, preds, average='weighted')
        comparison[name] = {
            'accuracy': round(float(acc), 4),
            'precision': round(float(prec), 4),
            'recall': round(float(rec), 4),
            'f1': round(float(f1), 4),
        }
        print(f"{name}: Accuracy={acc:.4f}, Precision={prec:.4f}, Recall={rec:.4f}, F1={f1:.4f}")

    # Deploy Logistic Regression (provides calibrated predict_proba for 50% confidence threshold)
    lr_model = models['LogisticRegression']
    y_pred = lr_model.predict(X_test_vec)
    labels = sorted(df['category'].unique())

    report_text = classification_report(y_test, y_pred, target_names=labels)
    print("\nLogistic Regression Classification Report:\n", report_text)

    # Save confusion matrix figure
    cm = confusion_matrix(y_test, y_pred, labels=labels)
    plt.figure(figsize=(9, 7))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=labels, yticklabels=labels)
    plt.title('Grievance Classifier Confusion Matrix (Logistic Regression)')
    plt.xlabel('Predicted')
    plt.ylabel('Actual')
    plt.tight_layout()
    plt.savefig(ARTIFACTS_DIR / 'confusion_matrix.png', dpi=150)
    plt.close()

    # Save vectorizer, model, and metrics
    joblib.dump(vectorizer, ARTIFACTS_DIR / 'vectorizer.joblib')
    joblib.dump(lr_model, ARTIFACTS_DIR / 'classifier.joblib')

    metrics_payload = {
        'dataset_size': len(df),
        'train_size': len(X_train),
        'test_size': len(X_test),
        'classes': labels,
        'comparison': comparison,
        'deployed_model': 'LogisticRegression',
    }
    with (ARTIFACTS_DIR / 'metrics.json').open('w', encoding='utf-8') as f:
        json.dump(metrics_payload, f, indent=2)

    print(f"Saved model artifacts to {ARTIFACTS_DIR}")


if __name__ == '__main__':
    train_and_evaluate()
