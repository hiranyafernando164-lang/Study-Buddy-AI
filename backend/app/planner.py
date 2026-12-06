"""Smart study planner: schedules the next days by priority, weak and urgent topics first.

priority = (1 - readiness) x (topic weight / 3) x exam urgency x (1 + overdue bonus)
Each planned session is added to a virtual history, so the model re-estimates readiness for the following days and the
plan naturally rotates topics and brings back ones that are fading.
"""
import math
from datetime import date, timedelta

from . import readiness as rd

SLOT = 30


def _kind(state: dict) -> tuple[str, int]:
    if state["readiness"] < 50:
        return "Learn", SLOT
    quiz_gap = state["quiz_avg"] is None or state["days_since"] > 10
    return ("Quiz", 20) if quiz_gap and state["readiness"] >= 55 else ("Review", SLOT)


def _reason(topic: dict, state: dict, days_to_exam: int | None) -> str:
    if days_to_exam is not None and days_to_exam <= 14:
        return f"{topic['course_name']} exam in {days_to_exam} day{'s' if days_to_exam != 1 else ''}"
    if not state["started"]:
        return "Not started yet"
    if state["readiness"] < 40:
        return f"Weak spot, {round(state['readiness'])}% ready"
    if state["overdue_days"] > 0:
        return f"Review due {state['overdue_days']} day{'s' if state['overdue_days'] != 1 else ''} ago"
    return "Keeps it fresh"


def build_plan(topics: list[dict], sessions_by_topic: dict, today: date, days: int = 7, daily_minutes: int = 90) -> list[dict]:
    virtual: dict[int, list[dict]] = {}
    plan = []
    slots = max(1, min(8, daily_minutes // 20))
    for d in range(days):
        day = today + timedelta(days=d)
        live = [t for t in topics if not t["exam_date"] or date.fromisoformat(t["exam_date"]) >= day]
        merged = {t["id"]: sessions_by_topic.get(t["id"], []) + virtual.get(t["id"], []) for t in live}
        st = rd.states(live, merged, day)
        scored = []
        for t in live:
            s = st[t["id"]]
            days_to = (date.fromisoformat(t["exam_date"]) - day).days if t["exam_date"] else None
            urgency = 1 + 2 * math.exp(-days_to / 14) if days_to is not None else 1.0
            bonus = 0.25 * (1 + min(max(s["overdue_days"], 0), 5) / 5) if s["overdue_days"] > 0 or not s["started"] else 0.0
            done_today = d == 0 and any(x["date"] == day.isoformat() for x in sessions_by_topic.get(t["id"], []))
            pr = (1 - s["readiness"] / 100) * (t["weight"] / 3) * urgency * (1 + bonus)
            scored.append((pr, t, s, days_to, done_today))
        scored.sort(key=lambda x: -x[0])
        items, used = [], 0
        for pr, t, s, days_to, done_today in scored:
            if len(items) >= slots or pr < 0.04:
                break
            kind, minutes = _kind(s)
            if used + minutes > daily_minutes and items:
                continue
            used += minutes
            items.append({"topic_id": t["id"], "topic": t["name"], "course": t["course_name"], "color": t["color"], "minutes": minutes, "kind": kind,
                          "reason": _reason(t, s, days_to), "readiness": round(s["readiness"]), "done": done_today})
            if not done_today:
                virtual.setdefault(t["id"], []).append({"date": day.isoformat(), "minutes": minutes, "kind": "study", "score": None})
        plan.append({"date": day.isoformat(), "total_minutes": used, "items": items})
    return plan
