"""Intent classifier for StudyBot.

TF-IDF over word n-grams and character n-grams (robust to typos) feeding a logistic regression. It is trained when the server
starts, on template generated examples (see nlu_data.py), and its held-out accuracy is measured on every training run.
"""
import re
from functools import lru_cache

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline

from . import nlu_data

THRESHOLD = 0.32


def _norm(s: str) -> str:
    s = s.lower().replace("’", "'")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9'%/+:=>| .?-]", " ", s)).strip()


def _pipeline() -> Pipeline:
    feats = FeatureUnion([
        ("word", TfidfVectorizer(preprocessor=_norm, ngram_range=(1, 2), sublinear_tf=True, min_df=1)),
        ("char", TfidfVectorizer(preprocessor=_norm, analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2)),
    ])
    return Pipeline([("f", feats), ("clf", LogisticRegression(C=30, max_iter=2000))])


@lru_cache(maxsize=1)
def model() -> dict:
    xs, ys = nlu_data.build()
    xtr, xte, ytr, yte = train_test_split(xs, ys, test_size=0.2, random_state=1, stratify=ys)
    held = _pipeline().fit(xtr, ytr)
    acc = float(np.mean(held.predict(xte) == np.array(yte)))
    final = _pipeline().fit(xs, ys)
    return {"pipe": final, "labels": list(final.classes_), "examples": len(xs), "intents": len(set(ys)), "holdout_accuracy": round(acc, 4)}


def classify(text: str) -> tuple[str, float, list[tuple[str, float]]]:
    """Return (intent, confidence, top3). Intent is 'fallback' when the model is not confident enough."""
    m = model()
    proba = m["pipe"].predict_proba([text])[0]
    order = np.argsort(proba)[::-1]
    top = [(m["labels"][i], float(proba[i])) for i in order[:3]]
    intent, conf = top[0]
    return (intent if conf >= THRESHOLD else "fallback"), conf, top


def info() -> dict:
    m = model()
    return {k: m[k] for k in ("examples", "intents", "holdout_accuracy")} | {"labels": m["labels"], "model": "TF-IDF (word + char n-grams) + logistic regression"}
