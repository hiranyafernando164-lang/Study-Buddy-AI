"""Deterministic demo data: three courses, 18 topics and three weeks of study sessions."""
import random
from datetime import date, timedelta

COURSES = [
    ("Database Systems", "#F97316", 9, [("ER Modelling", 3, 3, 1.3), ("Normalization", 4, 2, 1.1), ("SQL Joins", 5, 4, 1.6), ("Transactions and ACID", 4, 2, 1.0), ("Indexing", 3, 3, 1.0), ("Query Optimization", 2, 2, 0.5)]),
    ("Data Structures and Algorithms", "#6366F1", 16, [("Arrays and Linked Lists", 3, 4, 1.4), ("Stacks and Queues", 2, 4, 1.2), ("Trees and BSTs", 5, 3, 1.3), ("Graph Traversal", 5, 2, 0.8), ("Sorting Algorithms", 4, 4, 1.2), ("Big-O Analysis", 4, 3, 0.9), ("Hash Tables", 3, 2, 0.6)]),
    ("Software Engineering", "#10B981", 26, [("Agile and Scrum", 3, 4, 0.5), ("UML Diagrams", 3, 3, 0.35), ("Testing Strategies", 4, 2, 0.2), ("Design Patterns", 4, 2, 0.15), ("Requirements Engineering", 3, 3, 0.1)]),
]


def generate(today: date, seed: int = 11):
    """Return (courses, sessions). Each course has topics with a study 'appetite' that drives how often they appear."""
    rng = random.Random(seed)
    courses, sessions = [], []
    for name, color, exam_in, topics in COURSES:
        courses.append({"name": name, "color": color, "exam_date": (today + timedelta(days=exam_in)).isoformat(),
                        "topics": [{"name": n, "weight": w, "confidence": c} for n, w, c, _ in topics]})
    pool = [(ci, ti, appetite) for ci, (_, _, _, topics) in enumerate(COURSES) for ti, (_, _, _, appetite) in enumerate(topics)]
    for back in range(41, -1, -1):
        day = today - timedelta(days=back)
        skip = 0.0 if back <= 6 else 0.12 if back <= 14 else 0.35 if back <= 28 else 0.6
        if back > 0 and (rng.random() < skip or (day.weekday() == 6 and rng.random() < 0.7)):
            continue
        n = (rng.choice([3, 4, 4, 5]) if back <= 14 else rng.choice([2, 2, 3, 3])) if back > 0 else 3
        picks = rng.choices(pool, weights=[a ** 1.5 + 0.02 for _, _, a in pool], k=n)
        for ci, ti, appetite in picks:
            minutes = rng.choice([30, 40, 45, 60, 75])
            sessions.append({"course": ci, "topic": ti, "date": day.isoformat(), "minutes": minutes, "kind": "study", "score": None})
            if rng.random() < 0.3 * (0.6 + appetite):
                score = max(20, min(98, round(34 + 34 * appetite + rng.gauss(0, 8))))
                sessions.append({"course": ci, "topic": ti, "date": day.isoformat(), "minutes": 15, "kind": "quiz", "score": score})
    return courses, sessions


# (title, due in days, priority, minutes, course index). At most 2 open tasks fall on any one day (rule R6 allows 3).
TASKS = [("Submit database design report", 3, 1, 120, 0), ("Read chapters 5 and 6 on trees", 2, 2, 60, 1), ("Practice SQL join exercises", 5, 2, 45, 0),
         ("Prepare group presentation slides", 6, 2, 90, 2), ("Complete graph algorithms problem set", 8, 1, 120, 1), ("Write testing strategy summary", 12, 3, 60, 2)]
