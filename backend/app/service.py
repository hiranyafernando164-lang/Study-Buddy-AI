from datetime import date, timedelta

from fastapi import HTTPException

from . import readiness as rd


def get_profile(conn, uid: int) -> dict:
    r = conn.execute("SELECT * FROM profiles WHERE id=?", (uid,)).fetchone()
    if not r:
        raise HTTPException(404, "Profile not found")
    return dict(r)


def load(conn, uid: int):
    """All topics (with course info) and the sessions grouped by topic."""
    topics = [dict(r) for r in conn.execute(
        "SELECT t.*, c.name course_name, c.color, c.exam_date FROM topics t JOIN courses c ON c.id=t.course_id WHERE t.user_id=? ORDER BY c.id, t.id", (uid,))]
    by: dict[int, list[dict]] = {}
    for s in conn.execute("SELECT * FROM sessions WHERE user_id=? ORDER BY date, id", (uid,)):
        by.setdefault(s["topic_id"], []).append(dict(s))
    return topics, by


def topic_view(t: dict, st: dict) -> dict:
    return {"id": t["id"], "course_id": t["course_id"], "name": t["name"], "weight": t["weight"], "confidence": t["confidence"], "course": t["course_name"], "color": t["color"],
            "readiness": round(st["readiness"]), "hours": round(st["minutes"] / 60, 1), "quiz_avg": st["quiz_avg"], "last_reviewed": st["last_reviewed"], "reviews": st["reviews"],
            "due_date": st["due_date"], "overdue_days": st["overdue_days"], "started": st["started"]}


def course_summaries(conn, uid: int, today: date) -> list[dict]:
    topics, by = load(conn, uid)
    st = rd.states(topics, by, today)
    out = []
    for c in conn.execute("SELECT * FROM courses WHERE user_id=? ORDER BY id", (uid,)):
        ts = [t for t in topics if t["course_id"] == c["id"]]
        wsum = sum(t["weight"] for t in ts)
        ready = sum(st[t["id"]]["readiness"] * t["weight"] for t in ts) / wsum if wsum else 0.0
        d = dict(c)
        d.update({"topics": len(ts), "readiness": round(ready), "days_left": None, "exam": None})
        if c["exam_date"]:
            left = (date.fromisoformat(c["exam_date"]) - today).days
            d["days_left"] = left
            d["exam"] = rd.exam_status(ready, left) if left >= 0 else {"status": "finished", "expected": None}
        out.append(d)
    return out


def streak(days_with_study: set[str], today: date) -> int:
    d = today if today.isoformat() in days_with_study else today - timedelta(days=1)
    n = 0
    while d.isoformat() in days_with_study:
        n += 1
        d -= timedelta(days=1)
    return n


def due_reviews(topics: list[dict], st: dict, limit: int = 8) -> list[dict]:
    rows = []
    for t in topics:
        s = st[t["id"]]
        if s["started"] and s["overdue_days"] >= 0:
            rows.append({"topic_id": t["id"], "topic": t["name"], "course": t["course_name"], "color": t["color"], "readiness": round(s["readiness"]), "overdue_days": s["overdue_days"], "last_reviewed": s["last_reviewed"]})
    rows.sort(key=lambda r: (-r["overdue_days"], r["readiness"]))
    return rows[:limit]


# ======================================================================= v2
import datetime as _dt

from . import flashcards as fc, rules


def get_topic(conn, uid: int, tid: int) -> dict:
    r = conn.execute("SELECT t.*, c.name course_name, c.color, c.exam_date FROM topics t JOIN courses c ON c.id=t.course_id WHERE t.id=? AND t.user_id=?", (tid, uid)).fetchone()
    if not r:
        raise HTTPException(404, "Topic not found")
    return dict(r)


def get_course(conn, uid: int, cid: int) -> dict:
    r = conn.execute("SELECT * FROM courses WHERE id=? AND user_id=?", (cid, uid)).fetchone()
    if not r:
        raise HTTPException(404, "Course not found")
    return dict(r)


def _readiness_of(t: dict, sessions: list[dict]) -> float:
    return rd.states([t], {t["id"]: sessions}, date.today())[t["id"]]["readiness"]


def add_session(conn, uid: int, topic_id: int, minutes: int, kind: str, score: int | None, day: date | None = None, note: str | None = None) -> dict:
    """Create a session. Enforces R1 (no future), R2 (daily cap) and R3 (score integrity)."""
    t = get_topic(conn, uid, topic_id)
    day = day or date.today()
    rules.r1_not_future(day)
    score = rules.r3_score_integrity(kind, score)
    rules.r2_daily_cap(conn, uid, day, minutes)
    prior = [dict(r) for r in conn.execute("SELECT * FROM sessions WHERE topic_id=? ORDER BY date, id", (topic_id,))]
    before = _readiness_of(t, prior)
    cur = conn.execute("INSERT INTO sessions (user_id,topic_id,date,minutes,kind,score,note) VALUES (?,?,?,?,?,?,?)", (uid, topic_id, day.isoformat(), minutes, kind, score, note))
    conn.commit()
    after = _readiness_of(t, prior + [{"date": day.isoformat(), "minutes": minutes, "kind": kind, "score": score}])
    return {"id": cur.lastrowid, "topic": t["name"], "course": t["course_name"], "minutes": minutes, "kind": kind, "score": score, "readiness_before": round(before), "readiness_after": round(after)}


def update_session(conn, uid: int, sid: int, fields: dict) -> dict:
    row = conn.execute("SELECT * FROM sessions WHERE id=? AND user_id=?", (sid, uid)).fetchone()
    if not row:
        raise HTTPException(404, "Session not found")
    cur = dict(row)
    new = {**cur, **{k: v for k, v in fields.items() if v is not None or k in ("note",)}}
    if fields.get("kind") == "study" and "score" not in fields:
        new["score"] = None            # switching quiz -> study drops the score
    day = _dt.date.fromisoformat(str(new["date"]))
    t = get_topic(conn, uid, new["topic_id"])
    rules.r1_not_future(day)
    new["score"] = rules.r3_score_integrity(new["kind"], new["score"])
    rules.r2_daily_cap(conn, uid, day, new["minutes"], exclude_id=sid)
    conn.execute("UPDATE sessions SET topic_id=?, date=?, minutes=?, kind=?, score=?, note=? WHERE id=?",
                 (t["id"], day.isoformat(), new["minutes"], new["kind"], new["score"], new.get("note"), sid))
    conn.commit()
    return {"ok": True}


def session_rows(conn, uid: int, days: int = 14, limit: int = 40) -> list[dict]:
    since = (date.today() - timedelta(days=days)).isoformat()
    rows = conn.execute("""SELECT s.id, s.date, s.minutes, s.kind, s.score, s.note, s.topic_id, t.name topic, c.name course, c.color FROM sessions s
                           JOIN topics t ON t.id=s.topic_id JOIN courses c ON c.id=t.course_id WHERE s.user_id=? AND s.date>=? ORDER BY s.date DESC, s.id DESC LIMIT ?""", (uid, since, limit)).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- courses & topics (rules R4, R5)
def create_course(conn, uid: int, name: str, exam: date | None, color: str | None, palette: list[str]) -> int:
    get_profile(conn, uid)
    rules.r4_exam_future(exam)
    rules.r5_unique(conn, "courses", "user_id=?", (uid,), name, "course")
    n = conn.execute("SELECT COUNT(*) n FROM courses WHERE user_id=?", (uid,)).fetchone()["n"]
    cur = conn.execute("INSERT INTO courses (user_id,name,color,exam_date) VALUES (?,?,?,?)", (uid, name.strip(), color or palette[n % len(palette)], exam.isoformat() if exam else None))
    conn.commit()
    return cur.lastrowid


def update_course(conn, uid: int, cid: int, name: str | None, exam: date | None, clear_exam: bool, color: str | None) -> None:
    row = get_course(conn, uid, cid)
    if name:
        rules.r5_unique(conn, "courses", "user_id=?", (uid,), name, "course", exclude_id=cid)
    if exam and not clear_exam and exam.isoformat() != row["exam_date"]:
        rules.r4_exam_future(exam)
    new_exam = None if clear_exam else (exam.isoformat() if exam else row["exam_date"])
    conn.execute("UPDATE courses SET name=?, exam_date=?, color=? WHERE id=?", ((name or row["name"]).strip(), new_exam, color or row["color"], cid))
    conn.commit()


def create_topic(conn, uid: int, cid: int, name: str, weight: int, confidence: int) -> int:
    get_profile(conn, uid)
    get_course(conn, uid, cid)
    rules.r5_unique(conn, "topics", "course_id=?", (cid,), name, "topic in this course")
    cur = conn.execute("INSERT INTO topics (course_id,user_id,name,weight,confidence) VALUES (?,?,?,?,?)", (cid, uid, name.strip(), weight, confidence))
    conn.commit()
    return cur.lastrowid


def update_topic(conn, uid: int, tid: int, name: str | None, weight: int | None, confidence: int | None, course_id: int | None = None) -> None:
    t = get_topic(conn, uid, tid)
    cid = course_id or t["course_id"]
    if course_id:
        get_course(conn, uid, course_id)
    if name or course_id:
        rules.r5_unique(conn, "topics", "course_id=?", (cid,), name or t["name"], "topic in this course", exclude_id=tid)
    conn.execute("UPDATE topics SET name=?, weight=?, confidence=?, course_id=? WHERE id=?", ((name or t["name"]).strip(), weight or t["weight"], confidence or t["confidence"], cid, tid))
    conn.commit()


# ---------------------------------------------------------------- tasks (rule R6)
def task_view(r, today: date) -> dict:
    d = dict(r)
    left = (date.fromisoformat(d["due_date"]) - today).days
    d["done"] = bool(d["done"])
    d["days_left"] = left
    d["overdue"] = left < 0 and not d["done"]
    return d


def list_tasks(conn, uid: int, status: str = "all") -> list[dict]:
    where = {"open": "AND t.done=0", "done": "AND t.done=1"}.get(status, "")
    rows = conn.execute(f"""SELECT t.*, c.name course, c.color FROM tasks t LEFT JOIN courses c ON c.id=t.course_id WHERE t.user_id=? {where}
                            ORDER BY t.done, t.due_date, t.priority, t.id""", (uid,)).fetchall()
    today = date.today()
    return [task_view(r, today) for r in rows]


def get_task(conn, uid: int, tid: int) -> dict:
    r = conn.execute("SELECT * FROM tasks WHERE id=? AND user_id=?", (tid, uid)).fetchone()
    if not r:
        raise HTTPException(404, "Task not found")
    return dict(r)


def create_task(conn, uid: int, title: str, due: date, priority: int = 2, est_minutes: int = 60, course_id: int | None = None) -> int:
    get_profile(conn, uid)
    if course_id:
        get_course(conn, uid, course_id)
    rules.r6_deadline(conn, uid, due)
    cur = conn.execute("INSERT INTO tasks (user_id,course_id,title,due_date,priority,est_minutes) VALUES (?,?,?,?,?,?)", (uid, course_id, title.strip(), due.isoformat(), priority, est_minutes))
    conn.commit()
    return cur.lastrowid


def update_task(conn, uid: int, tid: int, f: dict) -> None:
    row = get_task(conn, uid, tid)
    done = row["done"] if f.get("done") is None else int(f["done"])
    due = f.get("due_date") or _dt.date.fromisoformat(row["due_date"])
    if f.get("course_id"):
        get_course(conn, uid, f["course_id"])
    if not done:  # open tasks are subject to R6; the past-date check only applies when the date is being changed
        rules.r6_deadline(conn, uid, due, exclude_id=tid, check_past=bool(f.get("due_date")) and due.isoformat() != row["due_date"])
    conn.execute("UPDATE tasks SET title=?, due_date=?, priority=?, est_minutes=?, course_id=?, done=?, completed_at=? WHERE id=?",
                 ((f.get("title") or row["title"]).strip(), due.isoformat(), f.get("priority") or row["priority"], f.get("est_minutes") or row["est_minutes"],
                  f["course_id"] if f.get("course_id") else (None if f.get("clear_course") else row["course_id"]), done,
                  (date.today().isoformat() if done and not row["done"] else (row["completed_at"] if done else None)), tid))
    conn.commit()


# ---------------------------------------------------------------- decks and cards
def get_deck(conn, uid: int, did: int) -> dict:
    r = conn.execute("SELECT * FROM decks WHERE id=? AND user_id=?", (did, uid)).fetchone()
    if not r:
        raise HTTPException(404, "Deck not found")
    return dict(r)


def deck_summaries(conn, uid: int) -> list[dict]:
    today = date.today().isoformat()
    rows = conn.execute("""SELECT d.*, COUNT(c.id) cards, COALESCE(SUM(c.due_date<=?),0) due, COALESCE(SUM(c.reps=0),0) new,
                           COALESCE(SUM(c.interval>=21),0) mature FROM decks d LEFT JOIN cards c ON c.deck_id=d.id WHERE d.user_id=? GROUP BY d.id ORDER BY d.id""", (today, uid)).fetchall()
    return [dict(r) for r in rows]


def create_deck(conn, uid: int, name: str, color: str | None) -> int:
    get_profile(conn, uid)
    rules.r5_unique(conn, "decks", "user_id=?", (uid,), name, "deck")
    cur = conn.execute("INSERT INTO decks (user_id,name,color) VALUES (?,?,?)", (uid, name.strip(), color or "#FFD93D"))
    conn.commit()
    return cur.lastrowid


def update_deck(conn, uid: int, did: int, name: str | None, color: str | None) -> None:
    d = get_deck(conn, uid, did)
    if name:
        rules.r5_unique(conn, "decks", "user_id=?", (uid,), name, "deck", exclude_id=did)
    conn.execute("UPDATE decks SET name=?, color=? WHERE id=?", ((name or d["name"]).strip(), color or d["color"], did))
    conn.commit()


def create_card(conn, uid: int, deck_id: int, front: str, back: str) -> int:
    get_deck(conn, uid, deck_id)
    if conn.execute("SELECT 1 FROM cards WHERE deck_id=? AND lower(front)=lower(?)", (deck_id, front.strip())).fetchone():
        raise HTTPException(409, "That deck already has a card with the same question.")
    cur = conn.execute("INSERT INTO cards (deck_id,user_id,front,back,due_date) VALUES (?,?,?,?,?)", (deck_id, uid, front.strip(), back.strip(), date.today().isoformat()))
    conn.commit()
    return cur.lastrowid


def get_card(conn, uid: int, cid: int) -> dict:
    r = conn.execute("SELECT * FROM cards WHERE id=? AND user_id=?", (cid, uid)).fetchone()
    if not r:
        raise HTTPException(404, "Card not found")
    return dict(r)


def card_view(c: dict) -> dict:
    c = dict(c)
    c["next"] = fc.previews(c)
    return c


def review_card(conn, uid: int, cid: int, grade: int) -> dict:
    c = get_card(conn, uid, cid)
    s = fc.schedule(c, grade)
    conn.execute("UPDATE cards SET ease=?, reps=?, interval=?, lapses=?, due_date=?, last_reviewed=? WHERE id=?", (s["ease"], s["reps"], s["interval"], s["lapses"], s["due_date"], s["last_reviewed"], cid))
    conn.commit()
    return {**c, **s}


def study_queue(conn, uid: int, deck_id: int | None = None, limit: int = 20) -> list[dict]:
    today = date.today().isoformat()
    q = "SELECT c.*, d.name deck, d.color FROM cards c JOIN decks d ON d.id=c.deck_id WHERE c.user_id=? AND c.due_date<=?" + (" AND c.deck_id=?" if deck_id else "") + " ORDER BY c.due_date, c.reps, c.id LIMIT ?"
    args = (uid, today, deck_id, limit) if deck_id else (uid, today, limit)
    return [card_view(r) for r in conn.execute(q, args)]


def delete_profile(conn, uid: int) -> None:
    get_profile(conn, uid)
    for sql in ("DELETE FROM cards WHERE user_id=?", "DELETE FROM decks WHERE user_id=?", "DELETE FROM tasks WHERE user_id=?", "DELETE FROM sessions WHERE user_id=?",
                "DELETE FROM topics WHERE user_id=?", "DELETE FROM courses WHERE user_id=?", "DELETE FROM profiles WHERE id=?"):
        conn.execute(sql, (uid,))
    conn.commit()


def seed_demo_cards(conn, uid: int, course_names: list[str]) -> int:
    """One starter deck per demo course, built from the knowledge base. A few cards are marked as already learned."""
    from . import kb
    today = date.today()
    n = 0
    for i, name in enumerate(course_names):
        did = create_deck(conn, uid, name, ["#FFD93D", "#B79CFF", "#5ED3A0"][i % 3])
        for j, k in enumerate(c for c in kb.CONCEPTS if c["course"] == name):
            cid = create_card(conn, uid, did, k["q"], k["a"])
            if j % 3 == 0:  # learned: scheduled in the future so "due today" is realistic
                s = fc.schedule({"ease": 2.5, "reps": 2, "interval": 3, "lapses": 0}, 2, today)
                conn.execute("UPDATE cards SET ease=?, reps=?, interval=?, due_date=?, last_reviewed=? WHERE id=?", (s["ease"], s["reps"], s["interval"], (today + timedelta(days=2 + j % 5)).isoformat(), today.isoformat(), cid))
            n += 1
    conn.commit()
    return n
