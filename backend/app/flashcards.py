"""SM-2 style spaced repetition for flashcards.

Grades: 0 Again, 1 Hard, 2 Good, 3 Easy. Ease never drops below 1.3. A lapse (Again) resets the card to be seen again today.
"""
from datetime import date, timedelta

GRADES = {0: "Again", 1: "Hard", 2: "Good", 3: "Easy"}


def schedule(card: dict, grade: int, today: date | None = None) -> dict:
    today = today or date.today()
    ease, reps, interval, lapses = card["ease"], card["reps"], card["interval"], card["lapses"]
    if grade == 0:
        reps, interval, lapses, ease = 0, 0, lapses + 1, max(1.3, ease - 0.2)
    else:
        if reps == 0:
            interval = {1: 1, 2: 1, 3: 3}[grade]
        elif reps == 1:
            interval = {1: 2, 2: 3, 3: 5}[grade]
        else:
            interval = max(interval + 1, round(interval * ease * {1: 0.85, 2: 1.0, 3: 1.3}[grade]))
        ease = max(1.3, ease + {1: -0.15, 2: 0.0, 3: 0.15}[grade])
        reps += 1
    return {"ease": round(ease, 2), "reps": reps, "interval": interval, "lapses": lapses,
            "due_date": (today + timedelta(days=interval)).isoformat(), "last_reviewed": today.isoformat()}


def previews(card: dict, today: date | None = None) -> dict[int, int]:
    """Days until the next review for each grade, shown on the answer buttons."""
    return {g: schedule(card, g, today)["interval"] for g in GRADES}
