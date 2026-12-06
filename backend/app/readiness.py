"""Exam readiness model.

readiness = the model's estimate (0 to 100) of the chance you would score at least 70% on a quiz of the topic right now.

Features: your confidence rating (1-5), your recent quiz average, log of total minutes studied, days since you last
studied it, and the number of sessions. The classifier is a gradient boosted tree model with monotonic constraints, so
more study, better quiz scores or a more recent review can never lower the estimate, and a longer gap can never raise it.

It is trained on simulated study histories (a memory model with exponential forgetting whose stability grows with each
review). Replace the simulator with real quiz outcomes to personalise it.
"""
import math
from datetime import date, timedelta
from functools import lru_cache

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

PASS_MARK = 70
MAX_GAP = 60
INTERVALS = [(30, 1), (50, 2), (65, 4), (80, 7), (101, 14)]  # readiness below x -> review again after n days


def _simulate(n: int = 9000, seed: int = 0):
    rng = np.random.default_rng(seed)
    reviews = rng.integers(0, 31, n)
    minutes = reviews * rng.uniform(15, 55, n) * rng.uniform(0.6, 1.2, n)
    days = rng.integers(0, MAX_GAP + 1, n)
    skill = np.clip(0.85 * (1 - np.exp(-minutes / 220)) + rng.normal(0, 0.1, n), 0.02, 0.98)
    stability = 4 + 3 * np.log1p(reviews)
    retention = skill * np.exp(-days / stability)
    conf = np.clip(np.round(1 + 4 * np.clip(skill + rng.normal(0.08, 0.2, n), 0, 1)), 1, 5)
    quiz = np.clip(100 * (retention + rng.normal(0, 0.1, n)), 0, 100)
    quiz_avg = np.where(rng.random(n) < 0.6, quiz, conf * 18)
    y = rng.random(n) < 1 / (1 + np.exp(-9 * (retention - 0.45)))
    return np.column_stack([conf, quiz_avg, np.log1p(minutes), days, reviews]), y


@lru_cache(maxsize=1)
def _model():
    X, y = _simulate()
    return HistGradientBoostingClassifier(max_iter=150, max_depth=3, learning_rate=0.08, monotonic_cst=[1, 1, 1, -1, 1], random_state=0).fit(X, y)


def predict(rows: list[list[float]]) -> list[float]:
    if not rows:
        return []
    return [round(100 * float(p), 1) for p in _model().predict_proba(np.array(rows, dtype=float))[:, 1]]


def feature_row(confidence: int, quiz_avg: float | None, minutes: float, days_since: float, reviews: int) -> list[float]:
    prior = confidence * 18
    return [confidence, prior if quiz_avg is None else quiz_avg, math.log1p(minutes), min(days_since, MAX_GAP), min(reviews, 30)]


def _d(s) -> date:
    return s if isinstance(s, date) else date.fromisoformat(s)


def topic_features(topic: dict, sessions: list[dict], asof: date) -> dict:
    """Summarise a topic's study history up to `asof` and return the model features."""
    done = sorted((s for s in sessions if _d(s["date"]) <= asof), key=lambda s: _d(s["date"]))
    minutes = sum(s["minutes"] for s in done)
    last = _d(done[-1]["date"]) if done else None
    quizzes = [s for s in done if s["kind"] == "quiz" and s.get("score") is not None][-3:][::-1]
    quiz_avg = None
    if quizzes:
        w = [0.5, 0.3, 0.2][: len(quizzes)]
        quiz_avg = sum(q["score"] * wi for q, wi in zip(quizzes, w)) / sum(w)
    days_since = (asof - last).days if last else MAX_GAP
    return {"row": feature_row(topic["confidence"], quiz_avg, minutes, days_since, len(done)), "minutes": minutes, "last": last, "quiz_avg": quiz_avg, "days_since": days_since, "reviews": len(done)}


def review_interval(readiness: float) -> int:
    return next(days for limit, days in INTERVALS if readiness < limit)


def states(topics: list[dict], sessions_by_topic: dict, asof: date) -> dict[int, dict]:
    feats = {t["id"]: topic_features(t, sessions_by_topic.get(t["id"], []), asof) for t in topics}
    ids = list(feats)
    scores = predict([feats[i]["row"] for i in ids])
    out = {}
    for i, r in zip(ids, scores):
        f = feats[i]
        due = (f["last"] + timedelta(days=review_interval(r))) if f["last"] else asof
        out[i] = {"readiness": r, "minutes": f["minutes"], "last_reviewed": f["last"].isoformat() if f["last"] else None, "quiz_avg": None if f["quiz_avg"] is None else round(f["quiz_avg"]),
                  "reviews": f["reviews"], "days_since": f["days_since"], "due_date": due.isoformat(), "overdue_days": (asof - due).days, "started": f["last"] is not None}
    return out


def exam_status(readiness: float, days_left: int) -> dict:
    """Compare readiness with a simple expected-progress curve that reaches 75% on exam day."""
    expected = 75 * (1 - 0.8 * min(max(days_left, 0), 28) / 28)
    status = "on track" if readiness >= expected else "behind" if readiness >= expected - 12 else "at risk"
    return {"status": status, "expected": round(expected)}
