import datetime as dt
from contextlib import asynccontextmanager
from datetime import date, timedelta
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import bot, demo, nlu, planner, readiness as rd, rules, service
from .db import get_conn, init_db

COLORS = ["#FFD93D", "#B79CFF", "#5ED3A0", "#FF8A7A", "#6CB8FF", "#F9A8D4", "#FDBA74", "#A3E635"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    nlu.model()  # train StudyBot's classifier once at start-up
    yield


app = FastAPI(title="StudyBuddy API", version="2.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?", allow_methods=["*"], allow_headers=["*"])


class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    daily_minutes: int = Field(90, ge=30, le=480)
    weekly_goal_hours: float = Field(10, gt=0, le=80)


class SettingsIn(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=60)
    daily_minutes: int | None = Field(None, ge=30, le=480)
    weekly_goal_hours: float | None = Field(None, gt=0, le=80)


class CourseIn(BaseModel):
    user_id: int
    name: str = Field(min_length=1, max_length=60)
    exam_date: dt.date | None = None
    color: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")


class CoursePatch(BaseModel):
    user_id: int
    name: str | None = Field(None, min_length=1, max_length=60)
    exam_date: dt.date | None = None
    clear_exam: bool = False
    color: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")


class TopicIn(BaseModel):
    user_id: int
    course_id: int
    name: str = Field(min_length=1, max_length=80)
    weight: int = Field(3, ge=1, le=5)
    confidence: int = Field(3, ge=1, le=5)


class TopicPatch(BaseModel):
    user_id: int
    course_id: int | None = None
    name: str | None = Field(None, min_length=1, max_length=80)
    weight: int | None = Field(None, ge=1, le=5)
    confidence: int | None = Field(None, ge=1, le=5)


class SessionIn(BaseModel):
    user_id: int
    topic_id: int
    minutes: int = Field(ge=5, le=480)
    kind: Literal["study", "quiz"] = "study"
    score: int | None = Field(None, ge=0, le=100)
    date: dt.date | None = None
    note: str | None = Field(None, max_length=200)


class SessionPatch(BaseModel):
    user_id: int
    topic_id: int | None = None
    minutes: int | None = Field(None, ge=5, le=480)
    kind: Literal["study", "quiz"] | None = None
    score: int | None = Field(None, ge=0, le=100)
    date: dt.date | None = None
    note: str | None = Field(None, max_length=200)


class TaskIn(BaseModel):
    user_id: int
    title: str = Field(min_length=1, max_length=120)
    due_date: dt.date
    priority: int = Field(2, ge=1, le=3)
    est_minutes: int = Field(60, ge=5, le=1440)
    course_id: int | None = None


class TaskPatch(BaseModel):
    user_id: int
    title: str | None = Field(None, min_length=1, max_length=120)
    due_date: dt.date | None = None
    priority: int | None = Field(None, ge=1, le=3)
    est_minutes: int | None = Field(None, ge=5, le=1440)
    course_id: int | None = None
    clear_course: bool = False
    done: bool | None = None


class DeckIn(BaseModel):
    user_id: int
    name: str = Field(min_length=1, max_length=60)
    color: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")


class DeckPatch(BaseModel):
    user_id: int
    name: str | None = Field(None, min_length=1, max_length=60)
    color: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")


class CardIn(BaseModel):
    user_id: int
    deck_id: int
    front: str = Field(min_length=1, max_length=300)
    back: str = Field(min_length=1, max_length=600)


class CardPatch(BaseModel):
    user_id: int
    deck_id: int | None = None
    front: str | None = Field(None, min_length=1, max_length=300)
    back: str | None = Field(None, min_length=1, max_length=600)


class ReviewIn(BaseModel):
    user_id: int
    grade: int = Field(ge=0, le=3)


class ChatIn(BaseModel):
    user_id: int
    message: str = Field(min_length=1, max_length=500)
    state: dict | None = None


def _topic(conn, uid: int, tid: int) -> dict:
    return service.get_topic(conn, uid, tid)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/meta")
def meta():
    return {"colors": COLORS, "pass_mark": rd.PASS_MARK, "rules": rules.RULES}


@app.get("/rules")
def get_rules():
    return rules.RULES


@app.post("/profiles", status_code=201)
def create_profile(p: ProfileIn, conn=Depends(get_conn)):
    cur = conn.execute("INSERT INTO profiles (name, daily_minutes, weekly_goal_hours) VALUES (?,?,?)", (p.name.strip(), p.daily_minutes, p.weekly_goal_hours))
    conn.commit()
    return service.get_profile(conn, cur.lastrowid)


@app.get("/profiles/{uid}")
def get_profile(uid: int, conn=Depends(get_conn)):
    return service.get_profile(conn, uid)


@app.patch("/profiles/{uid}")
def update_settings(uid: int, s: SettingsIn, conn=Depends(get_conn)):
    p = service.get_profile(conn, uid)
    conn.execute("UPDATE profiles SET name=?, daily_minutes=?, weekly_goal_hours=? WHERE id=?", ((s.name or p["name"]).strip(), s.daily_minutes or p["daily_minutes"], s.weekly_goal_hours or p["weekly_goal_hours"], uid))
    conn.commit()
    return service.get_profile(conn, uid)


@app.delete("/profiles/{uid}")
def delete_profile(uid: int, conn=Depends(get_conn)):
    service.delete_profile(conn, uid)
    return {"ok": True}


@app.post("/demo/{uid}", status_code=201)
def load_demo(uid: int, conn=Depends(get_conn)):
    service.get_profile(conn, uid)
    if conn.execute("SELECT 1 FROM courses WHERE user_id=?", (uid,)).fetchone():
        raise HTTPException(409, "Demo data can only be loaded into an empty account.")
    courses, sessions = demo.generate(date.today())
    ids = []
    for c in courses:
        cid = conn.execute("INSERT INTO courses (user_id,name,color,exam_date) VALUES (?,?,?,?)", (uid, c["name"], c["color"], c["exam_date"])).lastrowid
        ids.append([conn.execute("INSERT INTO topics (course_id,user_id,name,weight,confidence,created_at) VALUES (?,?,?,?,?,?)",
                                 (cid, uid, t["name"], t["weight"], t["confidence"], (date.today() - timedelta(days=42)).isoformat())).lastrowid for t in c["topics"]])
    for s in sessions:
        conn.execute("INSERT INTO sessions (user_id,topic_id,date,minutes,kind,score) VALUES (?,?,?,?,?,?)", (uid, ids[s["course"]][s["topic"]], s["date"], s["minutes"], s["kind"], s["score"]))
    conn.commit()
    today = date.today()
    for title, days, pr, mins, ci in demo.TASKS:
        conn.execute("INSERT INTO tasks (user_id,course_id,title,due_date,priority,est_minutes) VALUES (?,?,?,?,?,?)",
                     (uid, conn.execute("SELECT id FROM courses WHERE user_id=? AND name=?", (uid, demo.COURSES[ci][0])).fetchone()["id"], title, (today + timedelta(days=days)).isoformat(), pr, mins))
    cards = service.seed_demo_cards(conn, uid, [c["name"] for c in courses])
    conn.commit()
    return {"courses": len(courses), "topics": sum(len(i) for i in ids), "sessions": len(sessions), "tasks": len(demo.TASKS), "cards": cards}


@app.get("/courses/{uid}")
def courses(uid: int, conn=Depends(get_conn)):
    service.get_profile(conn, uid)
    return service.course_summaries(conn, uid, date.today())


@app.post("/courses", status_code=201)
def add_course(c: CourseIn, conn=Depends(get_conn)):
    return {"id": service.create_course(conn, c.user_id, c.name, c.exam_date, c.color, COLORS)}


@app.patch("/courses/{cid}")
def patch_course(cid: int, p: CoursePatch, conn=Depends(get_conn)):
    service.update_course(conn, p.user_id, cid, p.name, p.exam_date, p.clear_exam, p.color)
    return {"ok": True}


@app.delete("/courses/{cid}")
def delete_course(cid: int, user_id: int, conn=Depends(get_conn)):
    service.get_course(conn, user_id, cid)
    conn.execute("DELETE FROM sessions WHERE topic_id IN (SELECT id FROM topics WHERE course_id=?)", (cid,))
    conn.execute("DELETE FROM topics WHERE course_id=?", (cid,))
    conn.execute("UPDATE tasks SET course_id=NULL WHERE course_id=?", (cid,))
    conn.execute("DELETE FROM courses WHERE id=?", (cid,))
    conn.commit()
    return {"ok": True}


@app.get("/topics/{uid}")
def topics(uid: int, course_id: int | None = None, conn=Depends(get_conn)):
    service.get_profile(conn, uid)
    ts, by = service.load(conn, uid)
    st = rd.states(ts, by, date.today())
    return [service.topic_view(t, st[t["id"]]) for t in ts if course_id is None or t["course_id"] == course_id]


@app.post("/topics", status_code=201)
def add_topic(t: TopicIn, conn=Depends(get_conn)):
    return {"id": service.create_topic(conn, t.user_id, t.course_id, t.name, t.weight, t.confidence)}


@app.patch("/topics/{tid}")
def patch_topic(tid: int, p: TopicPatch, conn=Depends(get_conn)):
    service.update_topic(conn, p.user_id, tid, p.name, p.weight, p.confidence, p.course_id)
    return {"ok": True}


@app.delete("/topics/{tid}")
def delete_topic(tid: int, user_id: int, conn=Depends(get_conn)):
    _topic(conn, user_id, tid)
    conn.execute("DELETE FROM sessions WHERE topic_id=?", (tid,))
    conn.execute("DELETE FROM topics WHERE id=?", (tid,))
    conn.commit()
    return {"ok": True}


@app.post("/sessions", status_code=201)
def log_session(s: SessionIn, conn=Depends(get_conn)):
    service.get_profile(conn, s.user_id)
    return service.add_session(conn, s.user_id, s.topic_id, s.minutes, s.kind, s.score, s.date, s.note)


@app.get("/sessions/{uid}")
def recent_sessions(uid: int, days: int = Query(14, ge=1, le=400), limit: int = Query(40, ge=1, le=500), conn=Depends(get_conn)):
    service.get_profile(conn, uid)
    return service.session_rows(conn, uid, days, limit)


@app.patch("/sessions/{sid}")
def patch_session(sid: int, p: SessionPatch, conn=Depends(get_conn)):
    fields = p.model_dump(exclude={"user_id"}, exclude_unset=True)
    if fields.get("date"):
        fields["date"] = fields["date"].isoformat()
    return service.update_session(conn, p.user_id, sid, fields)


@app.delete("/sessions/{sid}")
def delete_session(sid: int, user_id: int, conn=Depends(get_conn)):
    cur = conn.execute("DELETE FROM sessions WHERE id=? AND user_id=?", (sid, user_id))
    conn.commit()
    if not cur.rowcount:
        raise HTTPException(404, "Session not found")
    return {"ok": True}


@app.get("/plan/{uid}")
def plan(uid: int, days: int = Query(7, ge=1, le=14), conn=Depends(get_conn)):
    p = service.get_profile(conn, uid)
    ts, by = service.load(conn, uid)
    today = date.today()
    st = rd.states(ts, by, today)
    return {"days": planner.build_plan(ts, by, today, days, p["daily_minutes"]), "due": service.due_reviews(ts, st)}


@app.get("/dashboard/{uid}")
def dashboard(uid: int, conn=Depends(get_conn)):
    p = service.get_profile(conn, uid)
    ts, by = service.load(conn, uid)
    today = date.today()
    st = rd.states(ts, by, today)
    wsum = sum(t["weight"] for t in ts)
    overall = round(sum(st[t["id"]]["readiness"] * t["weight"] for t in ts) / wsum) if wsum else 0
    study_days = {r["date"] for r in conn.execute("SELECT DISTINCT date FROM sessions WHERE user_id=?", (uid,))}
    monday = today - timedelta(days=today.weekday())
    week_min = conn.execute("SELECT COALESCE(SUM(minutes),0) m FROM sessions WHERE user_id=? AND date>=?", (uid, monday.isoformat())).fetchone()["m"]
    today_min = conn.execute("SELECT COALESCE(SUM(minutes),0) m FROM sessions WHERE user_id=? AND date=?", (uid, today.isoformat())).fetchone()["m"]
    hm = {r["date"]: r["m"] for r in conn.execute("SELECT date, SUM(minutes) m FROM sessions WHERE user_id=? AND date>=? GROUP BY date", (uid, (today - timedelta(days=83)).isoformat()))}
    today_plan = planner.build_plan(ts, by, today, 1, p["daily_minutes"])[0] if ts else {"items": [], "total_minutes": 0}
    exams = sorted((c for c in service.course_summaries(conn, uid, today) if c["days_left"] is not None and c["days_left"] >= 0), key=lambda c: c["days_left"])
    return {"streak": service.streak(study_days, today), "week_hours": round(week_min / 60, 1), "goal_hours": p["weekly_goal_hours"], "today_minutes": today_min,
            "daily_minutes": p["daily_minutes"], "overall_readiness": overall, "today_plan": today_plan, "due": service.due_reviews(ts, st, 5), "exams": exams[:4],
            "has_content": bool(ts), "cards_due": conn.execute("SELECT COUNT(*) n FROM cards WHERE user_id=? AND due_date<=?", (uid, today.isoformat())).fetchone()["n"],
            "tasks": [t for t in service.list_tasks(conn, uid, "open") if t["days_left"] <= 7][:5], "open_tasks": conn.execute("SELECT COUNT(*) n FROM tasks WHERE user_id=? AND done=0", (uid,)).fetchone()["n"],
            "heatmap": [{"date": (today - timedelta(days=i)).isoformat(), "minutes": hm.get((today - timedelta(days=i)).isoformat(), 0)} for i in range(83, -1, -1)]}


@app.get("/analytics/{uid}")
def analytics(uid: int, conn=Depends(get_conn)):
    p = service.get_profile(conn, uid)
    ts, by = service.load(conn, uid)
    today = date.today()
    mins = {r["date"]: r["m"] for r in conn.execute("SELECT date, SUM(minutes) m FROM sessions WHERE user_id=? AND date>=? GROUP BY date", (uid, (today - timedelta(days=13)).isoformat()))}
    daily = [{"date": (today - timedelta(days=i)).isoformat(), "minutes": mins.get((today - timedelta(days=i)).isoformat(), 0)} for i in range(13, -1, -1)]
    trend = []
    for i in range(7, -1, -1):
        asof = today - timedelta(days=7 * i)
        started = [t for t in ts if any(date.fromisoformat(s["date"]) <= asof for s in by.get(t["id"], []))]
        if started:
            st = rd.states(started, by, asof)
            w = sum(t["weight"] for t in started)
            trend.append({"date": asof.isoformat(), "readiness": round(sum(st[t["id"]]["readiness"] * t["weight"] for t in started) / w)})
        else:
            trend.append({"date": asof.isoformat(), "readiness": None})
    by_course = [dict(r) for r in conn.execute("""SELECT c.name course, c.color, SUM(s.minutes) minutes FROM sessions s JOIN topics t ON t.id=s.topic_id JOIN courses c ON c.id=t.course_id
                                                   WHERE s.user_id=? AND s.date>=? GROUP BY c.id ORDER BY minutes DESC""", (uid, (today - timedelta(days=29)).isoformat()))]
    tot = conn.execute("SELECT COUNT(*) n, COALESCE(SUM(minutes),0) m, AVG(score) q FROM sessions WHERE user_id=?", (uid,)).fetchone()
    return {"daily": daily, "goal_hours": p["weekly_goal_hours"], "trend": trend, "by_course": by_course,
            "totals": {"sessions": tot["n"], "hours": round(tot["m"] / 60, 1), "avg_quiz": None if tot["q"] is None else round(tot["q"])}}


# ------------------------------------------------------------------ tasks
@app.get("/tasks/{uid}")
def tasks(uid: int, status: Literal["all", "open", "done"] = "all", conn=Depends(get_conn)):
    service.get_profile(conn, uid)
    return service.list_tasks(conn, uid, status)


@app.post("/tasks", status_code=201)
def add_task(t: TaskIn, conn=Depends(get_conn)):
    return {"id": service.create_task(conn, t.user_id, t.title, t.due_date, t.priority, t.est_minutes, t.course_id)}


@app.patch("/tasks/{tid}")
def patch_task(tid: int, p: TaskPatch, conn=Depends(get_conn)):
    service.update_task(conn, p.user_id, tid, p.model_dump(exclude={"user_id"}))
    return {"ok": True}


@app.delete("/tasks/{tid}")
def delete_task(tid: int, user_id: int, conn=Depends(get_conn)):
    service.get_task(conn, user_id, tid)
    conn.execute("DELETE FROM tasks WHERE id=?", (tid,))
    conn.commit()
    return {"ok": True}


# ------------------------------------------------------------------ flashcards
@app.get("/decks/{uid}")
def decks(uid: int, conn=Depends(get_conn)):
    service.get_profile(conn, uid)
    return service.deck_summaries(conn, uid)


@app.post("/decks", status_code=201)
def add_deck(d: DeckIn, conn=Depends(get_conn)):
    return {"id": service.create_deck(conn, d.user_id, d.name, d.color)}


@app.patch("/decks/{did}")
def patch_deck(did: int, p: DeckPatch, conn=Depends(get_conn)):
    service.update_deck(conn, p.user_id, did, p.name, p.color)
    return {"ok": True}


@app.delete("/decks/{did}")
def delete_deck(did: int, user_id: int, conn=Depends(get_conn)):
    service.get_deck(conn, user_id, did)
    conn.execute("DELETE FROM cards WHERE deck_id=?", (did,))
    conn.execute("DELETE FROM decks WHERE id=?", (did,))
    conn.commit()
    return {"ok": True}


@app.get("/cards/{uid}")
def cards(uid: int, deck_id: int | None = None, conn=Depends(get_conn)):
    service.get_profile(conn, uid)
    q = "SELECT * FROM cards WHERE user_id=?" + (" AND deck_id=?" if deck_id else "") + " ORDER BY id"
    return [service.card_view(r) for r in conn.execute(q, (uid, deck_id) if deck_id else (uid,))]


@app.post("/cards", status_code=201)
def add_card(c: CardIn, conn=Depends(get_conn)):
    return {"id": service.create_card(conn, c.user_id, c.deck_id, c.front, c.back)}


@app.patch("/cards/{cid}")
def patch_card(cid: int, p: CardPatch, conn=Depends(get_conn)):
    card = service.get_card(conn, p.user_id, cid)
    if p.deck_id:
        service.get_deck(conn, p.user_id, p.deck_id)
    conn.execute("UPDATE cards SET front=?, back=?, deck_id=? WHERE id=?", ((p.front or card["front"]).strip(), (p.back or card["back"]).strip(), p.deck_id or card["deck_id"], cid))
    conn.commit()
    return {"ok": True}


@app.delete("/cards/{cid}")
def delete_card(cid: int, user_id: int, conn=Depends(get_conn)):
    service.get_card(conn, user_id, cid)
    conn.execute("DELETE FROM cards WHERE id=?", (cid,))
    conn.commit()
    return {"ok": True}


@app.get("/study/{uid}")
def study(uid: int, deck_id: int | None = None, limit: int = Query(20, ge=1, le=100), conn=Depends(get_conn)):
    service.get_profile(conn, uid)
    return service.study_queue(conn, uid, deck_id, limit)


@app.post("/cards/{cid}/review")
def review(cid: int, r: ReviewIn, conn=Depends(get_conn)):
    return service.card_view(service.review_card(conn, r.user_id, cid, r.grade))


# ------------------------------------------------------------------ StudyBot
@app.post("/chat")
def chat(m: ChatIn, conn=Depends(get_conn)):
    service.get_profile(conn, m.user_id)
    return bot.respond(conn, m.user_id, m.message, m.state)


@app.get("/chat/info")
def chat_info():
    return nlu.info()
