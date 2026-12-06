"""StudyBot: intent classification + entity extraction + actions on the user's real data.

It never calls an outside service. The conversation is stateless on the server: the client sends back the `state` it was
given (a pending question or a flashcard quiz in progress). Every write goes through the same service layer and rules
(R1 to R6) as the REST API.
"""
import difflib
import random
import re
from datetime import date, timedelta
from functools import lru_cache

from fastapi import HTTPException
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from . import entities as en, kb, nlu, planner, readiness as rd, rules, service
from .flashcards import GRADES

PALETTE = ["#FFD93D", "#B79CFF", "#5ED3A0", "#FF8A7A", "#6CB8FF"]
CRISIS = re.compile(r"\b(suicid\w*|kill myself|end my life|self[- ]?harm|hurt myself|don'?t want to (?:live|be here)|want to die)\b", re.I)
CHIPS = ["What should I study today?", "Quiz me", "Show my tasks", "How ready am I?"]


# ----------------------------------------------------------------------------- knowledge retrieval
@lru_cache(maxsize=1)
def _kb_index():
    docs = [{"kind": "concept", **c, "doc": f"{c['title']} {c['title']} {c['keywords']} {c['text']}"} for c in kb.CONCEPTS]
    docs += [{"kind": "tip", **t, "doc": f"{t['title']} {t['title']} {t['keywords']} {t['text']}"} for t in kb.TIPS]
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english", preprocessor=lambda s: en.re.sub(r"[^a-z0-9 ]", " ", s.lower()))
    mat = vec.fit_transform([d["doc"] for d in docs])
    return docs, vec, mat


QUESTION_LEAD = re.compile(r"^(?:please\s+)?(?:can you\s+|could you\s+)?(?:explain|define|describe|teach me|tell me about|help me (?:understand|with)|what(?:'s| is| are| does| exactly is)|how does|how do|why do we use|i don'?t understand|give me (?:a )?(?:quick )?(?:explanation|definition) of|i need a definition of|what is meant by|break down)\s*(?:the idea behind\s+|to me\s+)?", re.I)


def lookup(query: str, kind: str | None = None, min_score: float = 0.16):
    docs, vec, mat = _kb_index()
    q = QUESTION_LEAD.sub("", query.strip()).rstrip("?. ")
    q = re.sub(r"\b(?:mean|means|work|works|simply|to me|for me)\b", " ", q, flags=re.I)
    if not en.toks(q):
        return None
    scores = cosine_similarity(vec.transform([q]), mat)[0]
    qt = {en.stem(t) for t in en.toks(q)}
    for i, d in enumerate(docs):  # exact title or keyword hits beat vague overlap
        title = {en.stem(t) for t in en.toks(d["title"])}
        kw = {en.stem(t) for t in en.toks(d["keywords"])}
        if qt and qt <= title:
            scores[i] += 0.5
        elif qt and qt <= (title | kw):
            scores[i] += 0.2
    order = [i for i in scores.argsort()[::-1] if kind is None or docs[i]["kind"] == kind]
    if not order or scores[order[0]] < min_score:
        return None
    return docs[order[0]], float(scores[order[0]]), [docs[i] for i in order[1:3] if scores[i] >= max(min_score, 0.55 * scores[order[0]])]


# ----------------------------------------------------------------------------- context
class Ctx:
    def __init__(self, conn, uid, today):
        self.conn, self.uid, self.today = conn, uid, today
        self.profile = service.get_profile(conn, uid)
        self.topics, self.by = service.load(conn, uid)
        self.st = rd.states(self.topics, self.by, today)
        self._courses = None

    @property
    def courses(self):
        if self._courses is None:
            self._courses = service.course_summaries(self.conn, self.uid, self.today)
        return self._courses

    @property
    def tasks(self):
        return service.list_tasks(self.conn, self.uid)

    def decks(self):
        return service.deck_summaries(self.conn, self.uid)

    def overall(self):
        w = sum(t["weight"] for t in self.topics)
        return round(sum(self.st[t["id"]]["readiness"] * t["weight"] for t in self.topics) / w) if w else 0


def R(reply, *, items=None, chips=None, actions=None, state=None, card=None):
    return {"reply": reply, "items": items or [], "suggestions": chips or [], "actions": actions or [], "state": state, "card": card}


def _tone(r):
    return "good" if r >= 70 else "mid" if r >= 40 else "low"


def _fmt_date(d):
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return d.strftime("%a %d %b").replace(" 0", " ")


def _rel(days):
    return "today" if days == 0 else "tomorrow" if days == 1 else f"in {days} days" if days > 1 else f"{-days} day{'s' if days != -1 else ''} ago"


def _mins(n):
    return f"{n // 60}h {n % 60}m" if n >= 60 and n % 60 else f"{n // 60}h" if n >= 60 else f"{n} min"


def topic_choices(c: Ctx, n=4):
    ts = sorted(c.topics, key=lambda t: c.st[t["id"]]["readiness"])[:n]
    return [t["name"] for t in ts]


# ----------------------------------------------------------------------------- handlers
def h_greet(c, m, e):
    due_cards = sum(d["due"] for d in c.decks())
    soon = [t for t in c.tasks if not t["done"] and t["days_left"] <= 2]
    bits = []
    if due_cards:
        bits.append(f"{due_cards} flashcard{'s' if due_cards != 1 else ''} due")
    if soon:
        bits.append(f"{len(soon)} task{'s' if len(soon) != 1 else ''} due within 2 days")
    hour = __import__("datetime").datetime.now().hour
    hello = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
    extra = f" You have {' and '.join(bits)}." if bits else " Nothing urgent right now."
    return R(f"{hello}, {c.profile['name'].split()[0]}!{extra} What would you like to do?", chips=CHIPS)


def h_goodbye(c, m, e):
    return R("See you next time. Even ten minutes tomorrow keeps your streak alive.", chips=["What should I study today?"])


def h_thanks(c, m, e):
    return R(random.choice(["Happy to help.", "Any time. Want to log what you just studied?", "You're welcome. Keep going, you're doing well."]), chips=CHIPS)


def h_help(c, m, e):
    items = [
        {"title": "Log study or quizzes", "sub": '"I studied graph traversal for 45 minutes", "scored 80 on the SQL quiz"'},
        {"title": "Plan and priorities", "sub": '"What should I study today?", "show my weekly plan", "what is due for review?"'},
        {"title": "Readiness and exams", "sub": '"How ready am I for DSA?", "weakest topics", "when is my next exam?"'},
        {"title": "Tasks and deadlines", "sub": '"Add a task submit lab report by Friday", "show my tasks", "mark lab report as done", "delete the essay task"'},
        {"title": "Courses and topics", "sub": '"Add course Physics exam on 20 Dec", "add topic Enzymes to Biology"'},
        {"title": "Flashcards", "sub": '"flashcard: what is a view = a saved query", "quiz me on databases"'},
        {"title": "Explanations and tips", "sub": '"Explain normalization", "what is Dijkstra\'s algorithm?", "how do I stop procrastinating?"'},
        {"title": "App rules", "sub": '"What are the rules?" lists the six rules I follow.'},
    ]
    return R("I'm StudyBot. I work on your real data, so what I log or create shows up everywhere in the app. Here is what I understand:", items=items, chips=CHIPS)


def h_who(c, m, e):
    i = nlu.info()
    return R(f"I'm StudyBot, the assistant built into StudyBuddy. I'm not a person: I'm a small language model trained on {i['examples']:,} example sentences across {i['intents']} intents, plus a knowledge base of study notes. I run entirely inside this app.", chips=["What can you do?", "Explain recursion"])


def h_small(c, m, e):
    if re.search(r"joke|funny|laugh|bored", m, re.I):
        return R(random.choice(kb.JOKES), chips=["Another joke", "Quiz me"])
    if re.search(r"how are you|how's your day|how is it going|what's up|sup", m, re.I):
        return R("Doing great, thanks for asking. Ready when you are. What are we working on?", chips=CHIPS)
    return R("Thanks. Shall we do some studying?", chips=CHIPS)


def h_plan_today(c, m, e):
    if not c.topics:
        return R("You don't have any topics yet. Add a course and topics on the Courses page, or tell me: \"add course Physics\".", chips=["Add course Physics"])
    avail = e["minutes"] or c.profile["daily_minutes"]
    day = planner.build_plan(c.topics, c.by, c.today, 1, avail)[0]
    items = [{"title": f"{it['topic']}", "sub": f"{it['kind']} · {it['minutes']} min · {it['reason']}", "badge": f"{it['readiness']}%", "tone": _tone(it["readiness"])} for it in day["items"]]
    if not items:
        return R("Nothing urgent today. You're in good shape, so a light review is plenty.", chips=["Quiz me"])
    return R(f"Here is what I'd do today ({_mins(day['total_minutes'])}, most important first):", items=items, chips=[f"I studied {day['items'][0]['topic']} for {day['items'][0]['minutes']} minutes", "Show my weekly plan"])


def h_plan_week(c, m, e):
    if not c.topics:
        return h_plan_today(c, m, e)
    plan = planner.build_plan(c.topics, c.by, c.today, 7, c.profile["daily_minutes"])
    items = [{"title": _fmt_date(d["date"]), "sub": ", ".join(f"{i['topic']} ({i['kind']})" for i in d["items"][:4]) or "Rest day", "badge": _mins(d["total_minutes"])} for d in plan]
    return R("Your next seven days:", items=items, chips=["What should I study today?"])


def h_readiness(c, m, e):
    if not c.topics:
        return R("Add some topics first and I'll estimate your readiness.", chips=["Add course Physics"])
    t = en.best_match(m, c.topics)
    if t:
        s = c.st[t["id"]]
        last = f"last studied {_rel(-(c.today - date.fromisoformat(s['last_reviewed'])).days)}" if s["last_reviewed"] else "not studied yet"
        return R(f"**{t['name']}** ({t['course_name']}): about **{round(s['readiness'])}%** ready, {last}." + (f" Review {'is overdue' if s['overdue_days'] > 0 else 'is due'}." if s["started"] and s["overdue_days"] >= 0 else ""),
                 chips=[f"I studied {t['name']} for 30 minutes", f"Explain {t['name']}"])
    cs = en.best_match(m, c.courses)
    if cs:
        ex = f" Exam in {cs['days_left']} days ({cs['exam']['status']})." if cs["days_left"] is not None and cs["days_left"] >= 0 else ""
        ts = sorted([x for x in c.topics if x["course_id"] == cs["id"]], key=lambda x: c.st[x["id"]]["readiness"])
        items = [{"title": x["name"], "sub": f"confidence {x['confidence']}/5", "badge": f"{round(c.st[x['id']]['readiness'])}%", "tone": _tone(c.st[x["id"]]["readiness"])} for x in ts[:5]]
        return R(f"**{cs['name']}** readiness is **{cs['readiness']}%**.{ex} Weakest topics first:", items=items, chips=[f"Quiz me on {cs['name']}"])
    order = sorted(c.topics, key=lambda x: c.st[x["id"]]["readiness"])
    strong = re.search(r"best|strong", m, re.I) is not None
    pick = order[::-1][:4] if strong else order[:4]
    items = [{"title": x["name"], "sub": x["course_name"], "badge": f"{round(c.st[x['id']]['readiness'])}%", "tone": _tone(c.st[x["id"]]["readiness"])} for x in pick]
    return R(f"Overall you're about **{c.overall()}%** ready. Your {'strongest' if strong else 'weakest'} topics:", items=items, chips=[f"Explain {pick[0]['name']}", "What should I study today?"])


def h_exam(c, m, e):
    exams = sorted([x for x in c.courses if x["days_left"] is not None and x["days_left"] >= 0], key=lambda x: x["days_left"])
    pick = en.best_match(m, c.courses)
    if pick:
        exams = [x for x in exams if x["id"] == pick["id"]] or exams
    if not exams:
        return R("No upcoming exams are set. Tell me: \"add course Physics exam on 20 Dec\" or set a date on the Courses page.", chips=["Add course Physics exam on 20 Dec"])
    items = [{"title": x["name"], "sub": f"{_fmt_date(x['exam_date'])} · {x['exam']['status']}", "badge": f"{x['days_left']}d", "tone": "low" if x["exam"]["status"] == "at risk" else "mid" if x["exam"]["status"] == "behind" else "good"} for x in exams]
    first = exams[0]
    return R(f"Your next exam is **{first['name']}** {_rel(first['days_left'])} ({_fmt_date(first['exam_date'])}), readiness {first['readiness']}%.", items=items, chips=["What should I study today?"])


def h_due(c, m, e):
    rows = service.due_reviews(c.topics, c.st, 6)
    if not rows:
        return R("Nothing is due for review right now. Nice work keeping things fresh.", chips=["Quiz me", "What should I study today?"])
    items = [{"title": r["topic"], "sub": f"{r['course']} · last studied {r['last_reviewed']}", "badge": f"{r['readiness']}%", "tone": _tone(r["readiness"])} for r in rows]
    return R(f"{len(rows)} topic{'s' if len(rows) != 1 else ''} due for review, most overdue first:", items=items, chips=[f"I studied {rows[0]['topic']} for 20 minutes"])


def h_progress(c, m, e):
    monday = c.today - timedelta(days=c.today.weekday())
    q = lambda sql, *a: c.conn.execute(sql, a).fetchone()
    wk = q("SELECT COALESCE(SUM(minutes),0) m FROM sessions WHERE user_id=? AND date>=?", c.uid, monday.isoformat())["m"]
    td = q("SELECT COALESCE(SUM(minutes),0) m FROM sessions WHERE user_id=? AND date=?", c.uid, c.today.isoformat())["m"]
    n = q("SELECT COUNT(*) n FROM sessions WHERE user_id=?", c.uid)["n"]
    days = {r["date"] for r in c.conn.execute("SELECT DISTINCT date FROM sessions WHERE user_id=?", (c.uid,))}
    streak = service.streak(days, c.today)
    goal = c.profile["weekly_goal_hours"]
    pct = round(100 * wk / 60 / goal) if goal else 0
    items = [{"title": "This week", "sub": f"goal {goal:g} hours", "badge": f"{wk / 60:.1f}h"}, {"title": "Today", "sub": f"daily target {_mins(c.profile['daily_minutes'])}", "badge": _mins(td)},
             {"title": "Streak", "sub": "consecutive study days", "badge": f"{streak}"}, {"title": "Sessions logged", "sub": "all time", "badge": f"{n}"}]
    verdict = "You've hit your weekly goal." if pct >= 100 else f"That's {pct}% of your weekly goal."
    return R(f"{verdict}", items=items, chips=["What should I study today?"])


def _session(c, m, e, kind):
    topic = en.best_match(m, c.topics)
    slots = {"minutes": e["minutes"], "score": e["score"], "date": e["date"].isoformat() if e["date"] else None, "kind": kind, "topic_id": topic["id"] if topic else None}
    return _finish_session(c, slots)


def _finish_session(c, s):
    if not c.topics:
        return R("Add a course and topics first, then I can log sessions. Try: \"add course Physics\".", chips=["Add course Physics"])
    if s["topic_id"] is None:
        return R("Which topic was it?", chips=topic_choices(c), state={"mode": "slot", "intent": "session", "need": "topic", "slots": s})
    if s["kind"] == "quiz" and s["score"] is None:
        return R("What score did you get (0 to 100)?", chips=["60", "75", "90"], state={"mode": "slot", "intent": "session", "need": "score", "slots": s})
    if s["kind"] == "study" and not s["minutes"]:
        return R("How long did you study?", chips=["30 minutes", "45 minutes", "1 hour"], state={"mode": "slot", "intent": "session", "need": "minutes", "slots": s})
    minutes = s["minutes"] or 15
    day = date.fromisoformat(s["date"]) if s["date"] else c.today
    r = service.add_session(c.conn, c.uid, s["topic_id"], minutes, s["kind"], s["score"] if s["kind"] == "quiz" else None, day, "via StudyBot")
    what = f"a quiz ({r['score']}%)" if r["kind"] == "quiz" else _mins(r["minutes"])
    trend = "up" if r["readiness_after"] > r["readiness_before"] else "unchanged"
    extra = " Great score, that will help." if r["kind"] == "quiz" and r["score"] >= 80 else " Worth another look soon." if r["kind"] == "quiz" and r["score"] < 50 else ""
    return R(f"Logged {what} on **{r['topic']}**. Readiness {r['readiness_before']}% to {r['readiness_after']}% ({trend}).{extra}", chips=["What should I study next?", "Undo that"], actions=["session"])


def h_log_session(c, m, e):
    if e["score"] is not None and not e["minutes"] and re.search(r"quiz|test|exam|paper|mark", m, re.I):
        return _session(c, m, e, "quiz")
    return _session(c, m, e, "study")


def h_log_quiz(c, m, e):
    return _session(c, m, e, "quiz")


def h_undo(c, m, e):
    row = c.conn.execute("SELECT s.*, t.name topic FROM sessions s JOIN topics t ON t.id=s.topic_id WHERE s.user_id=? ORDER BY s.id DESC LIMIT 1", (c.uid,)).fetchone()
    if not row:
        return R("There is no session to undo.")
    c.conn.execute("DELETE FROM sessions WHERE id=?", (row["id"],))
    c.conn.commit()
    return R(f"Removed your last session: {_mins(row['minutes'])} {row['kind']} on **{row['topic']}** ({row['date']}).", actions=["session"], chips=["What should I study today?"])


def h_add_task(c, m, e, slots=None):
    s = slots or {}
    spans = [e["date_span"], e["dur_span"]]
    title = s.get("title") or en.task_title(m, spans)
    due = s.get("due") or (e["date"].isoformat() if e["date"] else None)
    if not title:
        return R("What is the task? For example: \"submit lab report by Friday\".", chips=["Finish the database assignment tomorrow"], state={"mode": "slot", "intent": "add_task", "need": "title", "slots": {"due": due, "priority": e["priority"]}})
    if not due:
        return R(f"When is **{title}** due?", chips=["Today", "Tomorrow", "Friday", "In 3 days"], state={"mode": "slot", "intent": "add_task", "need": "due", "slots": {"title": title, "priority": e["priority"] or s.get("priority")}})
    course = en.best_match(m, c.courses)
    tid = service.create_task(c.conn, c.uid, title, date.fromisoformat(due), e["priority"] or s.get("priority") or 2, e["minutes"] or 60, course["id"] if course else None)
    left = (date.fromisoformat(due) - c.today).days
    return R(f"Added task **{title}**, due {_fmt_date(due)} ({_rel(left)})" + (f", linked to {course['name']}" if course else "") + ".", actions=["task"], chips=["Show my tasks", "What should I study today?"])


def h_list_tasks(c, m, e):
    tasks = [t for t in c.tasks if not t["done"]]
    if re.search(r"overdue|late|missed", m, re.I):
        tasks = [t for t in tasks if t["overdue"]]
    elif re.search(r"this week|week|soon|coming up|upcoming", m, re.I):
        tasks = [t for t in tasks if t["days_left"] <= 7]
    elif e["date"]:
        tasks = [t for t in tasks if t["due_date"] == e["date"].isoformat()]
    if not tasks:
        return R("No matching open tasks. You're clear.", chips=["Add a task submit report by Friday"])
    items = [{"title": t["title"], "sub": f"{_fmt_date(t['due_date'])}" + (f" · {t['course']}" if t["course"] else ""), "badge": "overdue" if t["overdue"] else _rel(t["days_left"]), "tone": "low" if t["overdue"] or t["days_left"] <= 1 else "mid" if t["days_left"] <= 3 else "good"} for t in tasks[:8]]
    return R(f"{len(tasks)} open task{'s' if len(tasks) != 1 else ''}:", items=items, chips=[f"Mark {tasks[0]['title']} as done"])


def _task_match(c, m, open_only):
    pool = [t for t in c.tasks if not (open_only and t["done"])]
    return en.best_match(re.sub(r"\b(?:task|mark|done|complete|completed|finished|finish|delete|remove|tick|off|check|set|assignment|cancel|deadline|the|as|my|i)\b", " ", m, flags=re.I), pool, key="title", min_score=0.4)


def h_complete(c, m, e):
    t = _task_match(c, m, True)
    if not t:
        opts = [t["title"] for t in c.tasks if not t["done"]][:4]
        return R("I couldn't tell which task you mean." + (" Your open tasks are listed below." if opts else " You have no open tasks."), chips=[f"Mark {o} as done" for o in opts])
    service.update_task(c.conn, c.uid, t["id"], {"done": True})
    return R(f"Marked **{t['title']}** as done. Nice one.", actions=["task"], chips=["Show my tasks", "What should I study today?"])


def h_delete_task(c, m, e):
    t = _task_match(c, m, False)
    if not t:
        return R("I couldn't tell which task to delete. Say its name, for example \"delete the essay task\".", chips=["Show my tasks"])
    c.conn.execute("DELETE FROM tasks WHERE id=?", (t["id"],))
    c.conn.commit()
    return R(f"Deleted the task **{t['title']}**.", actions=["task"], chips=["Show my tasks"])


def _course_name(text, spans):
    t = text
    for s in sorted([s for s in spans if s], reverse=True):
        t = t[: s[0]] + " " + t[s[1]:]
    mm = re.search(r"(?:course|subject|class|module|taking|enrolled (?:in|on)|signed up for)\s+(?:called\s+|named\s+)?(?:in\s+)?(.+)", t, re.I)
    name = mm[1] if mm else re.sub(r"^(?:please\s+)?(?:add|create|new|set up|register)\s+(?:a\s+|the\s+)?(?:new\s+)?", "", t.strip(), flags=re.I)
    name = re.split(r"\s+(?:with|exam|test|final|due|and the|where|the exam)\b|[,;.]|\s+(?:on|by|for|as a course)\s*$", name, maxsplit=1, flags=re.I)[0]
    name = en.clean_spaces(re.sub(r"\b(?:as a course|as course)\b", "", name, flags=re.I))
    return (name[0].upper() + name[1:]) if len(name) >= 2 else None


def h_add_course(c, m, e):
    name = _course_name(m, [e["date_span"]])
    if not name:
        return R("What is the course called?", chips=["Physics", "Biology"], state={"mode": "slot", "intent": "add_course", "need": "name", "slots": {"exam": e["date"].isoformat() if e["date"] else None}})
    return _make_course(c, name, e["date"])


def _make_course(c, name, exam):
    service.create_course(c.conn, c.uid, name, exam, None, PALETTE)
    return R(f"Created the course **{name}**" + (f" with an exam on {_fmt_date(exam)}" if exam else "") + ". Add its topics when you're ready.", actions=["course"], chips=[f"Add topic Basics to {name}"])


def h_add_topic(c, m, e):
    mm = re.search(r"(?:topic|chapter|unit)\s+(?:called\s+|named\s+)?:?\s*(.+?)\s+(?:to|in|under|for|of)\s+(?:my\s+)?(.+)$", m, re.I) or re.search(r"^(?:please\s+)?(?:add|include|put|create)\s+(.+?)\s+(?:to|under|in)\s+(?:my\s+)?(.+?)(?:\s+as a topic)?$", m, re.I)
    if not mm:
        return R("Tell me the topic and the course, for example: \"add topic Enzymes to Biology\".", chips=[f"Add topic Review to {c.courses[0]['name']}"] if c.courses else [])
    name = en.clean_spaces(re.sub(r"\(.*?\)|\bcalled\b|\bnamed\b", "", mm[1]))
    course = en.best_match(mm[2], c.courses)
    if not course:
        names = [x["name"] for x in c.courses]
        return R(f"I couldn't find that course. Yours are: {', '.join(names) or 'none yet'}.", chips=[f"Add topic {name} to {n}" for n in names[:3]])
    name = name[0].upper() + name[1:]
    service.create_topic(c.conn, c.uid, course["id"], name, 3, 3)
    return R(f"Added topic **{name}** to **{course['name']}**.", actions=["topic"], chips=[f"I studied {name} for 30 minutes"])


def _deck_for(c, front, decks):
    """Pick the deck a card belongs to: by name, by the user's topics, or by the course a known concept belongs to."""
    d = en.best_match(front, decks)
    if d:
        return d
    t = en.best_match(front, c.topics) if c.topics else None
    if t:
        d = next((x for x in decks if x["name"].lower() == t["course_name"].lower()), None)
        if d:
            return d
    hit = lookup(front, kind="concept", min_score=0.2)
    if hit:
        return next((x for x in decks if x["name"].lower() == hit[0]["course"].lower()), None)
    return None


def h_add_card(c, m, e):
    pair = en.split_card(m)
    if not pair:
        return R("Give me the card as \"flashcard: question = answer\". For example: \"flashcard: what is a view = a saved query\".")
    front, back = pair
    decks = c.decks()
    deck = _deck_for(c, front, decks) or next((d for d in decks if d["name"] == "My cards"), None)
    did = deck["id"] if deck else service.create_deck(c.conn, c.uid, "My cards", "#FFD93D")
    service.create_card(c.conn, c.uid, did, front, back)
    name = deck["name"] if deck else "My cards"
    return R(f"Saved a flashcard in **{name}**.\n**Q:** {front}\n**A:** {back}", actions=["card"], chips=["Quiz me", "Add another flashcard"])


def h_explain(c, m, e):
    hit = lookup(m, kind="concept")
    own = c.conn.execute("SELECT front, back FROM cards WHERE user_id=?", (c.uid,)).fetchall()
    own_best = en.best_match(QUESTION_LEAD.sub("", m), [dict(r) for r in own], key="front", min_score=0.7) if own else None
    if hit:
        d, score, more = hit
        rel = [x["title"] for x in more]
        reply = f"**{d['title']}** ({d['course']}): {d['text']}"
        if own_best and score < 0.4:
            reply += f"\n\nFrom your own flashcards: {own_best['front']} {own_best['back']}"
        return R(reply, chips=[f"Explain {r}" for r in rel[:2]] + [f"flashcard: {d['q']} = {d['a']}"], actions=[])
    if own_best:
        return R(f"From your own flashcards: **{own_best['front']}** {own_best['back']}", chips=["Quiz me"])
    return R("I don't have notes on that yet. I know the database, data structures and software engineering basics. You can teach me by saving a flashcard: \"flashcard: your question = the answer\".",
             chips=["Explain normalization", "Explain Big-O notation", "Explain Scrum"])


def h_tips(c, m, e):
    hit = lookup(m, kind="tip", min_score=0.1)
    tip = hit[0] if hit else kb.TIPS[date.today().toordinal() % len(kb.TIPS)]
    extra = ""
    if c.topics and not hit:
        weakest = topic_choices(c, 1)[0]
        extra = f"\n\nFor you right now: start with **{weakest}**, your weakest topic, for one 25 minute block."
    return R(f"**{tip['title']}.** {tip['text']}{extra}", chips=["Another tip", "Explain active recall", "What should I study today?"])


def h_motivation(c, m, e):
    lines = ["That sounds heavy, and it's okay to feel that way. You don't have to do everything today. Let's make it small.",
             "Feeling stressed before exams is really common, and it usually means you care. Let's shrink the problem to one small step.",
             "Thanks for telling me. Motivation usually follows action, not the other way round, so we'll start tiny."]
    step = ""
    if c.topics:
        day = planner.build_plan(c.topics, c.by, c.today, 1, 30)[0]
        if day["items"]:
            it = day["items"][0]
            step = f"\n\nOne step: **{it['topic']}** for just 10 minutes. {it['reason']}. When it's done, tell me and I'll log it."
    return R(random.choice(lines) + step + "\n\nTake breaks, drink some water, and sleep well. That matters more than one extra hour.", chips=["Give me a study tip", "What should I study today?"])


def h_rules(c, m, e):
    items = [{"title": f"{r['id']} · {r['name']}", "sub": r["summary"]} for r in rules.RULES]
    return R("StudyBuddy follows six rules. I follow them too, so I'll tell you if something breaks one:", items=items, chips=["Log 12 hours of study", "What can you do?"])


def h_quiz(c, m, e):
    decks = c.decks()
    deck = en.best_match(m, decks) or en.best_match(m, c.courses) and en.best_match(en.best_match(m, c.courses)["name"], decks)
    did = deck["id"] if deck else None
    cards = service.study_queue(c.conn, c.uid, did, 5)
    if not cards:
        q = "SELECT c.*, d.name deck FROM cards c JOIN decks d ON d.id=c.deck_id WHERE c.user_id=?" + (" AND c.deck_id=?" if did else "") + " ORDER BY c.ease, c.id LIMIT 5"
        cards = [dict(r) for r in c.conn.execute(q, (c.uid, did) if did else (c.uid,))]
    if not cards:
        return R("You don't have any flashcards yet. Add one with \"flashcard: question = answer\", or load the demo data for starter decks.", chips=["flashcard: what is a view = a saved query"])
    st = {"mode": "quiz", "queue": [x["id"] for x in cards], "i": 0, "right": 0, "total": len(cards)}
    return _ask(c, st, f"Quiz time: {len(cards)} card{'s' if len(cards) != 1 else ''}. Answer in your own words, or say \"show\" to reveal, \"skip\" or \"stop\".\n\n")


def _ask(c, st, prefix=""):
    card = service.get_card(c.conn, c.uid, st["queue"][st["i"]])
    return R(f"{prefix}Card {st['i'] + 1} of {st['total']}: **{card['front']}**", state=st, chips=["show", "skip", "stop"], card={"front": card["front"], "n": st["i"] + 1, "of": st["total"]})


def _similarity(given: str, truth: str) -> float:
    g = {en.stem(t) for t in en.toks(given) if t not in en.STOP}
    t = [en.stem(x) for x in en.toks(truth) if x not in en.STOP]
    if not g or not t:
        return 0.0
    hit = sum(any(en._tok_match(x, y) for y in g) for x in t) / len(t)
    prec = sum(any(en._tok_match(x, y) for y in t) for x in g) / len(g)
    ratio = difflib.SequenceMatcher(None, " ".join(en.toks(given)), " ".join(en.toks(truth))).ratio()
    return max(min(hit, 0.35 + prec), ratio)


def quiz_turn(c, m, st):
    low = m.strip().lower()
    if re.fullmatch(r"(stop|quit|exit|end|enough|done|finish|that's enough|i'm done)\W*", low):
        return _summary(st, early=True)
    cid = st["queue"][st["i"]]
    card = service.get_card(c.conn, c.uid, cid)
    if re.fullmatch(r"(skip|next|pass)\W*", low):
        return _advance(c, st, f"Skipped. The answer was: {card['back']}\n\n")
    if re.fullmatch(r"(show|reveal|answer|idk|i don'?t know|dont know|no idea|give up|show answer|\?)\W*", low):
        service.review_card(c.conn, c.uid, cid, 0)
        return _advance(c, st, f"Answer: **{card['back']}**\nI'll bring this one back today.\n\n", actions=["card"])
    sim = _similarity(m, card["back"])
    grade = 3 if sim >= 0.92 else 2 if sim >= 0.7 else 1 if sim >= 0.45 else 0
    r = service.review_card(c.conn, c.uid, cid, grade)
    if grade >= 2:
        st["right"] += 1
        msg = f"Correct. Next review in {r['interval']} day{'s' if r['interval'] != 1 else ''}.\n\n"
    elif grade == 1:
        msg = f"Close. Full answer: **{card['back']}**\nNext review in {r['interval']} day{'s' if r['interval'] != 1 else ''}.\n\n"
    else:
        msg = f"Not quite. The answer is: **{card['back']}**\nI'll ask again today.\n\n"
    return _advance(c, st, msg, actions=["card"])


def _advance(c, st, prefix, actions=None):
    st = {**st, "i": st["i"] + 1}
    if st["i"] >= st["total"]:
        out = _summary(st)
        out["reply"] = prefix + out["reply"]
        out["actions"] = actions or ["card"]
        return out
    out = _ask(c, st, prefix)
    out["actions"] = actions or []
    return out


def _summary(st, early=False):
    done = st["i"]
    right = st["right"]
    if done == 0:
        return R("Quiz stopped. No cards answered.", chips=CHIPS)
    pct = round(100 * right / done)
    verdict = "Excellent." if pct >= 80 else "Good effort, keep at it." if pct >= 50 else "Tough set. The missed cards will return soon."
    return R(f"{'Quiz stopped. ' if early else 'Quiz finished. '}You got **{right} of {done}** ({pct}%). {verdict}", chips=["Quiz me", "What should I study today?"], actions=["card"])


def h_fallback(c, m, e):
    t = en.best_match(m, c.topics) if c.topics else None
    if t and len(en.toks(m)) <= 4:
        return h_readiness(c, m, e)
    hit = lookup(m, min_score=0.22)
    if hit:
        d = hit[0]
        return R(f"Here is what I have on **{d['title']}**: {d['text']}", chips=CHIPS[:2])
    return R("I didn't quite catch that. I can log sessions, make a plan, manage tasks, courses and flashcards, quiz you and explain concepts. Try one of these:", chips=["What can you do?"] + CHIPS[:3])


HANDLERS = {"greet": h_greet, "goodbye": h_goodbye, "thanks": h_thanks, "help": h_help, "who_are_you": h_who, "smalltalk": h_small, "log_session": h_log_session, "log_quiz": h_log_quiz,
            "undo_last": h_undo, "plan_today": h_plan_today, "plan_week": h_plan_week, "readiness": h_readiness, "exam_countdown": h_exam, "due_reviews": h_due, "progress": h_progress,
            "add_task": h_add_task, "list_tasks": h_list_tasks, "complete_task": h_complete, "delete_task": h_delete_task, "add_course": h_add_course, "add_topic": h_add_topic,
            "add_card": h_add_card, "quiz_me": h_quiz, "explain": h_explain, "study_tips": h_tips, "motivation": h_motivation, "rules": h_rules, "fallback": h_fallback}


QUIZ_BREAKERS = {"plan_today", "plan_week", "list_tasks", "progress", "due_reviews", "help", "rules", "readiness", "motivation", "exam_countdown", "add_task", "log_session", "log_quiz", "undo_last", "greet", "goodbye", "thanks"}


def extract(m: str, today: date) -> dict:
    mins, dspan = en.find_duration(m)
    score, sspan = en.find_score(m, dspan)
    day, date_span = en.find_date(m, today)
    if sspan and date_span and sspan[0] < date_span[1] and date_span[0] < sspan[1]:
        day, date_span = None, None      # "7/10" is a score, not 7 October
    return {"minutes": mins, "dur_span": dspan, "score": score, "date": day, "date_span": date_span, "priority": en.find_priority(m)}


# ----------------------------------------------------------------------------- slot filling
def slot_turn(c, m, st):
    low = m.strip().lower()
    if re.fullmatch(r"(cancel|never ?mind|nvm|forget it|stop|no)\W*", low):
        return R("Okay, cancelled.", chips=CHIPS)
    need, s = st["need"], dict(st["slots"])
    e = extract(m, c.today)
    if st["intent"] == "session":
        if need == "topic":
            t = en.best_match(m, c.topics)
            if not t:
                return None
            s["topic_id"] = t["id"]
        elif need == "minutes":
            mins = e["minutes"] or (int(low) if re.fullmatch(r"\d{1,3}", low) else None)
            if not mins:
                return None
            s["minutes"] = mins
        elif need == "score":
            sc = e["score"] if e["score"] is not None else (int(low) if re.fullmatch(r"\d{1,3}", low) and int(low) <= 100 else None)
            if sc is None:
                return None
            s["score"] = sc
        return _finish_session(c, s)
    if st["intent"] == "add_task":
        if need == "title":
            title = en.task_title(m, [e["date_span"], e["dur_span"]])
            if not title:
                return None
            return h_add_task(c, m, e, {"title": title, "due": s.get("due") or (e["date"].isoformat() if e["date"] else None), "priority": s.get("priority")})
        if need == "due":
            if not e["date"]:
                return None
            return h_add_task(c, m, e, {"title": s["title"], "due": e["date"].isoformat(), "priority": s.get("priority")})
    if st["intent"] == "add_course" and need == "name":
        name = _course_name(m, [e["date_span"]]) or m.strip().title()
        return _make_course(c, name, e["date"] or (date.fromisoformat(s["exam"]) if s.get("exam") else None))
    return None


# ----------------------------------------------------------------------------- entry point
def respond(conn, uid: int, message: str, state: dict | None = None, today: date | None = None) -> dict:
    today = today or date.today()
    message = (message or "").strip()
    c = Ctx(conn, uid, today)
    try:
        out = _respond(c, message, state or None)
    except HTTPException as ex:
        out = R(f"I couldn't do that. {ex.detail}", chips=["What are the rules?", "What can you do?"])
        out["intent"], out["confidence"] = "error", 1.0
        return out
    return out


def _respond(c, m, state):
    if CRISIS.search(m):
        out = R("I'm really sorry you're feeling this way, and I'm glad you said it. You deserve support from a real person right now. Please contact your local emergency number or a crisis line, "
                "or reach out to someone you trust today. If you're in the US you can call or text 988. I'm here to help with studying, but your wellbeing matters far more than any exam.")
        out["intent"], out["confidence"] = "crisis", 1.0
        return out
    if state and state.get("mode") == "quiz":
        intent, conf, _ = nlu.classify(m)
        if conf >= 0.85 and intent in QUIZ_BREAKERS and len(en.toks(m)) >= 2:   # a command, not an answer: leave the quiz
            out = HANDLERS[intent](c, m, extract(m, c.today))
            out["reply"] = "Leaving the quiz. " + out["reply"]
            out["intent"], out["confidence"] = intent, round(conf, 3)
            return out
        out = quiz_turn(c, m, state)
        out["intent"], out["confidence"] = "quiz_answer", 1.0
        return out
    if state and state.get("mode") == "slot":
        out = slot_turn(c, m, state)
        if out is not None:
            out["intent"], out["confidence"] = state["intent"], 1.0
            return out
        intent, conf, _ = nlu.classify(m)
        if intent in ("fallback", "greet", "thanks") or conf < 0.6:
            q = {"topic": "Which topic? Pick one below.", "minutes": "I need a duration, for example \"45 minutes\".", "score": "I need a score from 0 to 100.", "title": "What is the task called?", "due": "When is it due? For example \"Friday\" or \"in 3 days\".", "name": "What should the course be called?"}[state["need"]]
            out = R(q, chips=(topic_choices(c) if state["need"] == "topic" else []) + ["cancel"], state=state)
            out["intent"], out["confidence"] = state["intent"], 1.0
            return out
    e = extract(m, c.today)
    explicit_card = re.search(r"\b(?:flash\s*cards?|cards?)\b", m, re.I) and en.split_card(m) or re.search(r"\bq(?:uestion)?\s*[:\-].+\ba(?:nswer)?\s*[:\-]", m, re.I) or re.search(r"=>|::", m)
    if explicit_card and en.split_card(m):
        intent, conf, top = "add_card", 1.0, []
    else:
        intent, conf, top = nlu.classify(m)
    out = HANDLERS[intent](c, m, e)
    out["intent"], out["confidence"] = intent, round(conf, 3)
    return out
