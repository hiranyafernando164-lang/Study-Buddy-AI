"""The six business rules StudyBuddy enforces. Every write path (REST API, focus timer and StudyBot) goes through here.

A violation returns HTTP 422 with a message that starts with the rule id, for example "[R2] ...".
"""
from datetime import date

from fastapi import HTTPException

DAILY_CAP_MINUTES = 600
MAX_OPEN_TASKS_PER_DAY = 3

RULES = [
    {"id": "R1", "name": "No future logging", "applies": "Study sessions",
     "summary": "A session can only be logged for today or an earlier date."},
    {"id": "R2", "name": "Daily study cap", "applies": "Study sessions",
     "summary": f"Logged study time is capped at {DAILY_CAP_MINUTES // 60} hours per day, so sessions cannot be double counted or inflated."},
    {"id": "R3", "name": "Score integrity", "applies": "Study sessions",
     "summary": "A quiz session needs a score from 0 to 100. A study session must not carry a score."},
    {"id": "R4", "name": "Exams are in the future", "applies": "Courses",
     "summary": "An exam date must be today or later when it is set or changed."},
    {"id": "R5", "name": "Unique names", "applies": "Courses, topics, decks",
     "summary": "Course and deck names are unique per account and topic names are unique inside a course, ignoring upper and lower case."},
    {"id": "R6", "name": "Realistic deadlines", "applies": "Tasks",
     "summary": f"A task cannot be due in the past, and no more than {MAX_OPEN_TASKS_PER_DAY} open tasks may be due on the same day."},
]


def violation(rule: str, message: str):
    raise HTTPException(422, f"[{rule}] {message}")


def r1_not_future(day: date, today: date | None = None):
    if day > (today or date.today()):
        violation("R1", "You can't log a session in the future.")


def r2_daily_cap(conn, uid: int, day: date, minutes: int, exclude_id: int | None = None):
    row = conn.execute("SELECT COALESCE(SUM(minutes),0) m FROM sessions WHERE user_id=? AND date=? AND id IS NOT ?", (uid, day.isoformat(), exclude_id)).fetchone()
    total = row["m"] + minutes
    if total > DAILY_CAP_MINUTES:
        left = max(0, DAILY_CAP_MINUTES - row["m"])
        violation("R2", f"That would make {total // 60}h {total % 60}m on {day.isoformat()}. The daily cap is {DAILY_CAP_MINUTES // 60} hours ({left} minutes left that day).")


def r3_score_integrity(kind: str, score: int | None) -> int | None:
    if kind == "quiz":
        if score is None:
            violation("R3", "Quiz sessions need a score from 0 to 100.")
        return score
    if score is not None:
        violation("R3", "Study sessions can't have a score. Log it as a quiz instead.")
    return None


def r4_exam_future(exam: date | None, today: date | None = None):
    if exam is not None and exam < (today or date.today()):
        violation("R4", "The exam date must be today or later.")


def r5_unique(conn, table: str, scope: str, params: tuple, name: str, what: str, exclude_id: int | None = None):
    row = conn.execute(f"SELECT 1 FROM {table} WHERE {scope} AND lower(name)=lower(?) AND id IS NOT ?", (*params, name.strip(), exclude_id)).fetchone()
    if row:
        violation("R5", f'You already have a {what} named "{name.strip()}".')


def r6_deadline(conn, uid: int, due: date, exclude_id: int | None = None, check_past: bool = True, today: date | None = None):
    if check_past and due < (today or date.today()):
        violation("R6", "A task can't be due in the past.")
    n = conn.execute("SELECT COUNT(*) n FROM tasks WHERE user_id=? AND due_date=? AND done=0 AND id IS NOT ?", (uid, due.isoformat(), exclude_id)).fetchone()["n"]
    if n >= MAX_OPEN_TASKS_PER_DAY:
        violation("R6", f"You already have {n} open tasks due on {due.isoformat()}. Move one or finish it first (limit {MAX_OPEN_TASKS_PER_DAY} per day).")
