"""v2 tests: full CRUD on every entity, the six business rules, flashcards (SM-2), StudyBot NLU and conversations."""
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import bot, entities as en, flashcards as fc, nlu
from app.main import app

sys.path.insert(0, str(Path(__file__).parent))
from nlu_cases import CASES  # noqa: E402

TODAY = date.today()
iso = lambda n: (TODAY + timedelta(days=n)).isoformat()


@pytest.fixture()
def api():
    with TestClient(app) as c:
        yield c


def user(api, name="Tester"):
    return api.post("/profiles", json={"name": name, "daily_minutes": 90, "weekly_goal_hours": 8}).json()["id"]


def setup(api, uid, exam=10):
    cid = api.post("/courses", json={"user_id": uid, "name": "Physics", "exam_date": iso(exam)}).json()["id"]
    tid = api.post("/topics", json={"user_id": uid, "course_id": cid, "name": "Optics"}).json()["id"]
    return cid, tid


def chat(api, uid, msg, state=None):
    r = api.post("/chat", json={"user_id": uid, "message": msg, "state": state})
    assert r.status_code == 200, r.text
    return r.json()


# ===================================================================== CRUD
def test_crud_profile(api):
    uid = user(api)
    assert api.get(f"/profiles/{uid}").json()["name"] == "Tester"                                   # read
    assert api.patch(f"/profiles/{uid}", json={"name": "Nethmi", "weekly_goal_hours": 12}).json()["name"] == "Nethmi"   # update
    assert api.delete(f"/profiles/{uid}").status_code == 200                                         # delete
    assert api.get(f"/profiles/{uid}").status_code == 404


def test_delete_profile_removes_everything(api):
    uid = user(api)
    api.post(f"/demo/{uid}")
    assert api.delete(f"/profiles/{uid}").status_code == 200
    conn = sqlite3.connect(__import__("os").environ["STUDYBUDDY_DB"])
    for t in ("courses", "topics", "sessions", "tasks", "decks", "cards"):
        assert conn.execute(f"SELECT COUNT(*) FROM {t} WHERE user_id=?", (uid,)).fetchone()[0] == 0


def test_crud_courses_and_topics(api):
    uid = user(api)
    cid, tid = setup(api, uid)
    assert [c["name"] for c in api.get(f"/courses/{uid}").json()] == ["Physics"]                      # read
    api.patch(f"/courses/{cid}", json={"user_id": uid, "name": "Physics 101", "color": "#FF8A7A"})    # update
    c = api.get(f"/courses/{uid}").json()[0]
    assert c["name"] == "Physics 101" and c["color"] == "#FF8A7A" and c["topics"] == 1
    api.patch(f"/topics/{tid}", json={"user_id": uid, "name": "Wave Optics", "weight": 5, "confidence": 2})
    t = api.get(f"/topics/{uid}").json()[0]
    assert (t["name"], t["weight"], t["confidence"]) == ("Wave Optics", 5, 2)
    other = api.post("/courses", json={"user_id": uid, "name": "Maths"}).json()["id"]
    api.patch(f"/topics/{tid}", json={"user_id": uid, "course_id": other})                            # move topic
    assert api.get(f"/topics/{uid}", params={"course_id": other}).json()[0]["name"] == "Wave Optics"
    assert api.delete(f"/topics/{tid}", params={"user_id": uid}).status_code == 200                  # delete
    assert api.delete(f"/courses/{cid}", params={"user_id": uid}).status_code == 200
    assert [c["name"] for c in api.get(f"/courses/{uid}").json()] == ["Maths"]


def test_crud_sessions(api):
    uid = user(api)
    cid, tid = setup(api, uid)
    sid = api.post("/sessions", json={"user_id": uid, "topic_id": tid, "minutes": 40, "note": "lens"}).json()["id"]   # create
    row = api.get(f"/sessions/{uid}").json()[0]                                                       # read
    assert row["minutes"] == 40 and row["note"] == "lens"
    api.patch(f"/sessions/{sid}", json={"user_id": uid, "minutes": 55, "date": iso(-1), "note": "lens and mirrors"})   # update
    row = api.get(f"/sessions/{uid}").json()[0]
    assert (row["minutes"], row["date"], row["note"]) == (55, iso(-1), "lens and mirrors")
    api.patch(f"/sessions/{sid}", json={"user_id": uid, "kind": "quiz", "score": 77})
    assert api.get(f"/sessions/{uid}").json()[0]["score"] == 77
    api.patch(f"/sessions/{sid}", json={"user_id": uid, "kind": "study"})                              # quiz -> study drops the score
    assert api.get(f"/sessions/{uid}").json()[0]["score"] is None
    assert api.patch(f"/sessions/{sid}", json={"user_id": user(api, "x"), "minutes": 20}).status_code == 404
    assert api.delete(f"/sessions/{sid}", params={"user_id": uid}).status_code == 200                # delete
    assert api.get(f"/sessions/{uid}").json() == []


def test_crud_tasks(api):
    uid = user(api)
    cid, _ = setup(api, uid)
    tid = api.post("/tasks", json={"user_id": uid, "title": "Lab report", "due_date": iso(3), "priority": 1, "course_id": cid}).json()["id"]    # create
    t = api.get(f"/tasks/{uid}").json()[0]                                                            # read
    assert t["title"] == "Lab report" and t["course"] == "Physics" and t["days_left"] == 3 and not t["done"]
    api.patch(f"/tasks/{tid}", json={"user_id": uid, "title": "Lab report v2", "priority": 3, "due_date": iso(5)})                          # update
    t = api.get(f"/tasks/{uid}").json()[0]
    assert (t["title"], t["priority"], t["due_date"]) == ("Lab report v2", 3, iso(5))
    api.patch(f"/tasks/{tid}", json={"user_id": uid, "done": True})
    assert api.get(f"/tasks/{uid}", params={"status": "done"}).json()[0]["completed_at"] == TODAY.isoformat()
    assert api.get(f"/tasks/{uid}", params={"status": "open"}).json() == []
    api.patch(f"/tasks/{tid}", json={"user_id": uid, "done": False})
    assert api.get(f"/tasks/{uid}", params={"status": "open"}).json()[0]["completed_at"] is None
    api.patch(f"/tasks/{tid}", json={"user_id": uid, "clear_course": True})
    assert api.get(f"/tasks/{uid}").json()[0]["course_id"] is None
    assert api.delete(f"/tasks/{tid}", params={"user_id": uid}).status_code == 200                   # delete
    assert api.get(f"/tasks/{uid}").json() == []
    assert api.delete(f"/tasks/{tid}", params={"user_id": uid}).status_code == 404


def test_crud_decks_and_cards(api):
    uid = user(api)
    did = api.post("/decks", json={"user_id": uid, "name": "Physics", "color": "#B79CFF"}).json()["id"]     # create
    cid = api.post("/cards", json={"user_id": uid, "deck_id": did, "front": "Unit of force?", "back": "Newton"}).json()["id"]
    d = api.get(f"/decks/{uid}").json()[0]                                                           # read
    assert (d["name"], d["cards"], d["due"], d["new"]) == ("Physics", 1, 1, 1)
    assert api.get(f"/cards/{uid}", params={"deck_id": did}).json()[0]["front"] == "Unit of force?"
    api.patch(f"/decks/{did}", json={"user_id": uid, "name": "Physics basics"})                      # update
    api.patch(f"/cards/{cid}", json={"user_id": uid, "back": "The newton (N)"})
    assert api.get(f"/cards/{uid}").json()[0]["back"] == "The newton (N)"
    assert api.post("/cards", json={"user_id": uid, "deck_id": did, "front": "unit of force?", "back": "x"}).status_code == 409
    assert api.delete(f"/cards/{cid}", params={"user_id": uid}).status_code == 200                   # delete
    assert api.delete(f"/decks/{did}", params={"user_id": uid}).status_code == 200
    assert api.get(f"/decks/{uid}").json() == []


def test_ownership_is_enforced_everywhere(api):
    a, b = user(api, "A"), user(api, "B")
    cid, tid = setup(api, a)
    did = api.post("/decks", json={"user_id": a, "name": "D"}).json()["id"]
    card = api.post("/cards", json={"user_id": a, "deck_id": did, "front": "q", "back": "a"}).json()["id"]
    task = api.post("/tasks", json={"user_id": a, "title": "T", "due_date": iso(2)}).json()["id"]
    for method, url, body in [("patch", f"/courses/{cid}", {"user_id": b, "name": "x"}), ("patch", f"/topics/{tid}", {"user_id": b, "name": "x"}), ("patch", f"/tasks/{task}", {"user_id": b, "title": "x"}),
                              ("patch", f"/decks/{did}", {"user_id": b, "name": "x"}), ("patch", f"/cards/{card}", {"user_id": b, "front": "x"}), ("post", f"/cards/{card}/review", {"user_id": b, "grade": 2})]:
        assert getattr(api, method)(url, json=body).status_code == 404, url
    for url in (f"/courses/{cid}", f"/topics/{tid}", f"/tasks/{task}", f"/decks/{did}", f"/cards/{card}"):
        assert api.delete(url, params={"user_id": b}).status_code == 404, url


# ===================================================================== the six rules
def test_rules_endpoint_lists_six(api):
    rs = api.get("/rules").json()
    assert [r["id"] for r in rs] == ["R1", "R2", "R3", "R4", "R5", "R6"] and all(r["summary"] and r["name"] for r in rs)


def test_r1_no_future_sessions(api):
    uid = user(api); _, tid = setup(api, uid)
    r = api.post("/sessions", json={"user_id": uid, "topic_id": tid, "minutes": 30, "date": iso(1)})
    assert r.status_code == 422 and r.json()["detail"].startswith("[R1]")
    assert api.post("/sessions", json={"user_id": uid, "topic_id": tid, "minutes": 30, "date": iso(0)}).status_code == 201
    sid = api.get(f"/sessions/{uid}").json()[0]["id"]
    assert api.patch(f"/sessions/{sid}", json={"user_id": uid, "date": iso(2)}).json()["detail"].startswith("[R1]")


def test_r2_daily_cap(api):
    uid = user(api); _, tid = setup(api, uid)
    for _ in range(2):
        assert api.post("/sessions", json={"user_id": uid, "topic_id": tid, "minutes": 240}).status_code == 201     # 480 so far
    ok = api.post("/sessions", json={"user_id": uid, "topic_id": tid, "minutes": 120})                             # exactly 600
    assert ok.status_code == 201
    r = api.post("/sessions", json={"user_id": uid, "topic_id": tid, "minutes": 5})
    assert r.status_code == 422 and r.json()["detail"].startswith("[R2]") and "10 hours" in r.json()["detail"]
    assert api.post("/sessions", json={"user_id": uid, "topic_id": tid, "minutes": 60, "date": iso(-1)}).status_code == 201   # other days unaffected
    sid = api.get(f"/sessions/{uid}").json()[1]["id"]                                                              # editing counts the others only
    assert api.patch(f"/sessions/{sid}", json={"user_id": uid, "minutes": 240}).status_code == 200


def test_r2_applies_when_editing(api):
    uid = user(api); _, tid = setup(api, uid)
    api.post("/sessions", json={"user_id": uid, "topic_id": tid, "minutes": 400})
    api.post("/sessions", json={"user_id": uid, "topic_id": tid, "minutes": 100})
    sid = api.get(f"/sessions/{uid}").json()[0]["id"]          # the 100 minute one
    r = api.patch(f"/sessions/{sid}", json={"user_id": uid, "minutes": 250})
    assert r.status_code == 422 and r.json()["detail"].startswith("[R2]")
    assert api.patch(f"/sessions/{sid}", json={"user_id": uid, "minutes": 200}).status_code == 200


def test_r3_score_integrity(api):
    uid = user(api); _, tid = setup(api, uid)
    r = api.post("/sessions", json={"user_id": uid, "topic_id": tid, "minutes": 20, "kind": "quiz"})
    assert r.status_code == 422 and r.json()["detail"].startswith("[R3]")
    r = api.post("/sessions", json={"user_id": uid, "topic_id": tid, "minutes": 20, "kind": "study", "score": 80})
    assert r.status_code == 422 and r.json()["detail"].startswith("[R3]")
    assert api.post("/sessions", json={"user_id": uid, "topic_id": tid, "minutes": 20, "kind": "quiz", "score": 80}).status_code == 201
    assert api.post("/sessions", json={"user_id": uid, "topic_id": tid, "minutes": 20, "kind": "quiz", "score": 101}).status_code == 422


def test_r4_exam_dates_must_be_future(api):
    uid = user(api)
    r = api.post("/courses", json={"user_id": uid, "name": "Old", "exam_date": iso(-1)})
    assert r.status_code == 422 and r.json()["detail"].startswith("[R4]")
    assert api.post("/courses", json={"user_id": uid, "name": "Today", "exam_date": iso(0)}).status_code == 201
    cid = api.post("/courses", json={"user_id": uid, "name": "Later", "exam_date": iso(5)}).json()["id"]
    assert api.patch(f"/courses/{cid}", json={"user_id": uid, "exam_date": iso(-3)}).json()["detail"].startswith("[R4]")
    assert api.patch(f"/courses/{cid}", json={"user_id": uid, "exam_date": iso(9)}).status_code == 200


def test_r5_unique_names(api):
    uid, other = user(api), user(api, "Other")
    cid, tid = setup(api, uid)
    assert api.post("/courses", json={"user_id": uid, "name": "physics"}).json()["detail"].startswith("[R5]")
    assert api.post("/courses", json={"user_id": other, "name": "Physics"}).status_code == 201          # per account
    assert api.post("/topics", json={"user_id": uid, "course_id": cid, "name": " OPTICS "}).json()["detail"].startswith("[R5]")
    c2 = api.post("/courses", json={"user_id": uid, "name": "Maths"}).json()["id"]
    assert api.post("/topics", json={"user_id": uid, "course_id": c2, "name": "Optics"}).status_code == 201   # per course
    assert api.patch(f"/courses/{c2}", json={"user_id": uid, "name": "PHYSICS"}).json()["detail"].startswith("[R5]")
    assert api.patch(f"/courses/{c2}", json={"user_id": uid, "name": "MATHS"}).status_code == 200      # renaming to itself in other case is fine
    api.post("/decks", json={"user_id": uid, "name": "Deck"})
    assert api.post("/decks", json={"user_id": uid, "name": "deck"}).json()["detail"].startswith("[R5]")


def test_r6_realistic_deadlines(api):
    uid = user(api)
    r = api.post("/tasks", json={"user_id": uid, "title": "Late", "due_date": iso(-1)})
    assert r.status_code == 422 and r.json()["detail"].startswith("[R6]")
    ids = [api.post("/tasks", json={"user_id": uid, "title": f"T{i}", "due_date": iso(4)}).json()["id"] for i in range(3)]
    r = api.post("/tasks", json={"user_id": uid, "title": "T4", "due_date": iso(4)})
    assert r.status_code == 422 and r.json()["detail"].startswith("[R6]") and "3 open tasks" in r.json()["detail"]
    assert api.post("/tasks", json={"user_id": uid, "title": "Other day", "due_date": iso(5)}).status_code == 201
    api.patch(f"/tasks/{ids[0]}", json={"user_id": uid, "done": True})                                  # finishing frees a slot
    assert api.post("/tasks", json={"user_id": uid, "title": "T4", "due_date": iso(4)}).status_code == 201
    assert api.patch(f"/tasks/{ids[0]}", json={"user_id": uid, "done": False}).json()["detail"].startswith("[R6]")   # reopening would break the limit
    other = api.post("/tasks", json={"user_id": uid, "title": "Mover", "due_date": iso(9)}).json()["id"]
    assert api.patch(f"/tasks/{other}", json={"user_id": uid, "due_date": iso(4)}).json()["detail"].startswith("[R6]")
    assert api.patch(f"/tasks/{other}", json={"user_id": uid, "due_date": iso(-2)}).json()["detail"].startswith("[R6]")


def test_an_overdue_task_can_still_be_completed_or_renamed(api):
    uid = user(api)
    tid = api.post("/tasks", json={"user_id": uid, "title": "Old", "due_date": iso(1)}).json()["id"]
    conn = sqlite3.connect(__import__("os").environ["STUDYBUDDY_DB"]); conn.execute("UPDATE tasks SET due_date=? WHERE id=?", (iso(-3), tid)); conn.commit(); conn.close()
    assert api.get(f"/tasks/{uid}").json()[0]["overdue"] is True
    assert api.patch(f"/tasks/{tid}", json={"user_id": uid, "title": "Old task"}).status_code == 200
    assert api.patch(f"/tasks/{tid}", json={"user_id": uid, "done": True}).status_code == 200


# ===================================================================== flashcards
def test_sm2_scheduling():
    card = {"ease": 2.5, "reps": 0, "interval": 0, "lapses": 0}
    s1 = fc.schedule(card, 2, TODAY)
    assert s1["interval"] == 1 and s1["reps"] == 1
    s2 = fc.schedule({**card, **s1}, 2, TODAY)
    assert s2["interval"] == 3
    s3 = fc.schedule({**card, **s2}, 2, TODAY)
    assert s3["interval"] == round(3 * 2.5)
    assert fc.schedule({**card, **s3}, 3, TODAY)["interval"] > s3["interval"] * 2.5 > 0 and fc.schedule({**card, **s3}, 3, TODAY)["ease"] > s3["ease"]
    lapse = fc.schedule({**card, **s3}, 0, TODAY)
    assert lapse["interval"] == 0 and lapse["reps"] == 0 and lapse["lapses"] == 1 and lapse["ease"] < s3["ease"] and lapse["due_date"] == TODAY.isoformat()
    assert fc.schedule({"ease": 1.3, "reps": 5, "interval": 10, "lapses": 0}, 1, TODAY)["ease"] == 1.3     # floor
    hard, good, easy = (fc.schedule({**card, **s3}, g, TODAY)["interval"] for g in (1, 2, 3))
    assert hard < good < easy


def test_review_flow_and_study_queue(api):
    uid = user(api)
    did = api.post("/decks", json={"user_id": uid, "name": "D"}).json()["id"]
    ids = [api.post("/cards", json={"user_id": uid, "deck_id": did, "front": f"q{i}", "back": f"a{i}"}).json()["id"] for i in range(3)]
    assert len(api.get(f"/study/{uid}").json()) == 3
    r = api.post(f"/cards/{ids[0]}/review", json={"user_id": uid, "grade": 2}).json()
    assert r["interval"] == 1 and r["due_date"] == iso(1) and set(r["next"]) == {"0", "1", "2", "3"}
    q = api.get(f"/study/{uid}").json()
    assert len(q) == 2 and ids[0] not in [c["id"] for c in q]
    api.post(f"/cards/{ids[1]}/review", json={"user_id": uid, "grade": 0})
    assert ids[1] in [c["id"] for c in api.get(f"/study/{uid}").json()]                              # lapsed card comes straight back
    assert api.post(f"/cards/{ids[2]}/review", json={"user_id": uid, "grade": 9}).status_code == 422


# ===================================================================== NLU
def test_nlu_accuracy_on_unseen_phrases():
    wrong = [(t, y, nlu.classify(t)[0]) for t, y in CASES if nlu.classify(t)[0] != y]
    acc = 1 - len(wrong) / len(CASES)
    assert acc >= 0.92, wrong
    assert nlu.info()["intents"] >= 25 and nlu.info()["examples"] > 1500 and nlu.info()["holdout_accuracy"] > 0.9


def test_nlu_falls_back_on_nonsense():
    for s in ("zxqv blorp", "the purple elephant dances at midnight", "asdf jkl"):
        assert nlu.classify(s)[0] == "fallback", s


def test_entities():
    t = date(2026, 12, 5)   # a Saturday
    assert en.find_duration("studied for 1h30 today")[0] == 90 and en.find_duration("an hour and a half")[0] == 90 and en.find_duration("half an hour")[0] == 30
    assert en.find_duration("2.5 hours")[0] == 150 and en.find_duration("45 mins")[0] == 45 and en.find_duration("nothing here")[0] is None
    d, sp = en.find_duration("studied sql for 45 minutes and scored 80")
    assert en.find_score("studied sql for 45 minutes and scored 80", sp)[0] == 80
    assert en.find_score("got 7/10")[0] == 70 and en.find_score("scored 92%")[0] == 92 and en.find_score("quiz score: 64")[0] == 64
    assert en.find_date("due tomorrow", t)[0] == date(2026, 12, 6) and en.find_date("in 3 days", t)[0] == date(2026, 12, 8)
    assert en.find_date("on friday", t)[0] == date(2026, 12, 11) and en.find_date("next monday", t)[0] == date(2026, 12, 7)
    assert en.find_date("exam on 20 dec", t)[0] == date(2026, 12, 20) and en.find_date("3 january", t)[0] == date(2027, 1, 3) and en.find_date("2026-12-24", t)[0] == date(2026, 12, 24)
    assert en.find_priority("urgent: call tutor") == 1 and en.find_priority("low priority chore") == 3 and en.find_priority("normal") is None
    topics = [{"name": "SQL Joins"}, {"name": "Graph Traversal"}, {"name": "Sorting Algorithms"}, {"name": "Transactions and ACID"}, {"name": "Big-O Analysis"}]
    for text, want in [("did some sql join practice", "SQL Joins"), ("studied graph stuff", "Graph Traversal"), ("sorting", "Sorting Algorithms"), ("acid", "Transactions and ACID"), ("big o", "Big-O Analysis")]:
        assert en.best_match(text, topics)["name"] == want, text
    assert en.best_match("what is the weather", topics) is None
    courses = [{"name": "Data Structures and Algorithms"}, {"name": "Database Systems"}]
    assert en.best_match("how ready am i for dsa", courses)["name"] == "Data Structures and Algorithms" and en.best_match("db", courses)["name"] == "Database Systems"
    assert en.split_card("flashcard: what is a view = a saved query") == ("what is a view", "a saved query")
    assert en.split_card("q: What is BFS? a: breadth first search") == ("What is BFS?", "breadth first search")
    assert en.task_title("remind me to email my tutor tomorrow", [en.find_date("remind me to email my tutor tomorrow", t)[1]]) == "Email my tutor"


# ===================================================================== StudyBot conversations
def demo_user(api):
    uid = user(api, "Alex Morgan")
    api.post(f"/demo/{uid}")
    return uid


def test_bot_logs_a_session_and_updates_data(api):
    uid = demo_user(api)
    before = api.get(f"/sessions/{uid}", params={"days": 1}).json()
    r = chat(api, uid, "I studied graph traversal for 25 minutes")
    assert r["intent"] == "log_session" and "Graph Traversal" in r["reply"] and "Readiness" in r["reply"] and "session" in r["actions"]
    after = api.get(f"/sessions/{uid}", params={"days": 1}).json()
    assert len(after) == len(before) + 1 and after[0]["minutes"] == 25 and after[0]["topic"] == "Graph Traversal"


def test_bot_logs_a_quiz_with_score(api):
    uid = demo_user(api)
    r = chat(api, uid, "I scored 7/10 on the SQL joins quiz")
    assert r["intent"] == "log_quiz" and "(70%)" in r["reply"]
    s = api.get(f"/sessions/{uid}", params={"days": 1}).json()[0]
    assert (s["kind"], s["score"], s["topic"]) == ("quiz", 70, "SQL Joins")


def test_bot_asks_for_missing_details_then_completes(api):
    uid = demo_user(api)
    r = chat(api, uid, "I studied for 40 minutes")
    assert r["state"]["need"] == "topic" and r["suggestions"]
    r = chat(api, uid, "hash tables", r["state"])
    assert "Hash Tables" in r["reply"] and r["state"] is None
    r = chat(api, uid, "log some study on indexing")
    assert r["state"]["need"] == "minutes"
    r = chat(api, uid, "45", r["state"])
    assert "Logged 45 min" in r["reply"]
    r = chat(api, uid, "I took a recursion quiz")
    assert r["state"] is None or r["state"]["need"] in ("topic", "score")


def test_bot_enforces_the_rules(api):
    uid = demo_user(api)
    r = chat(api, uid, "I studied graph traversal for 12 hours")
    assert "[R2]" in r["reply"] and r["intent"] == "error"
    r = chat(api, uid, "add a task read chapter 9 due 2020-01-01")
    assert "[R6]" in r["reply"]
    r = chat(api, uid, "add course Software Engineering")
    assert "[R5]" in r["reply"]
    r = chat(api, uid, "add course Chemistry exam on 2020-02-02")
    assert "[R4]" in r["reply"]
    r = chat(api, uid, "what are the rules")
    assert r["intent"] == "rules" and len(r["items"]) == 6


def test_bot_task_lifecycle_in_chat(api):
    uid = user(api)
    setup(api, uid)
    r = chat(api, uid, "add a high priority task submit lab report by friday")
    assert r["intent"] == "add_task" and "Submit lab report" in r["reply"] and "task" in r["actions"]
    t = api.get(f"/tasks/{uid}").json()[0]
    assert t["title"] == "Submit lab report" and t["priority"] == 1
    assert "Submit lab report" in chat(api, uid, "what tasks do i have")["items"][0]["title"]
    r = chat(api, uid, "remind me to email my tutor")
    assert r["state"]["need"] == "due"
    r = chat(api, uid, "tomorrow", r["state"])
    assert "Email my tutor" in r["reply"] and r["state"] is None
    assert "done" in chat(api, uid, "I finished the lab report")["reply"]
    assert api.get(f"/tasks/{uid}", params={"status": "done"}).json()[0]["title"] == "Submit lab report"
    assert "Deleted" in chat(api, uid, "delete the email task")["reply"]
    assert [x["title"] for x in api.get(f"/tasks/{uid}").json()] == ["Submit lab report"]


def test_bot_course_topic_card_creation(api):
    uid = demo_user(api)
    r = chat(api, uid, "add course Biology exam on 28 dec")
    assert "Biology" in r["reply"] and any(c["name"] == "Biology" for c in api.get(f"/courses/{uid}").json())
    r = chat(api, uid, "add topic Enzymes to Biology")
    assert "Enzymes" in r["reply"] and any(t["name"] == "Enzymes" for t in api.get(f"/topics/{uid}").json())
    r = chat(api, uid, "flashcard: what is a view in sql = a saved query that acts like a virtual table")
    assert r["intent"] == "add_card" and "Database Systems" in r["reply"]
    assert any(c["front"] == "what is a view in sql" for c in api.get(f"/cards/{uid}").json())


def test_bot_flashcard_quiz_grades_and_schedules(api):
    uid = demo_user(api)
    r = chat(api, uid, "quiz me on databases")
    st = r["state"]
    assert st["mode"] == "quiz" and r["card"]["n"] == 1 and "Card 1 of" in r["reply"]
    card = api.get(f"/cards/{uid}").json()
    front = r["card"]["front"]
    truth = next(c for c in card if c["front"] == front)
    r = chat(api, uid, truth["back"], st)                                  # perfect answer
    assert "Correct" in r["reply"] and r["state"]["i"] == 1
    refreshed = next(c for c in api.get(f"/cards/{uid}").json() if c["id"] == truth["id"])
    assert refreshed["reps"] >= 1 and refreshed["due_date"] > TODAY.isoformat()
    r = chat(api, uid, "no idea", r["state"])                              # reveal -> lapse, comes back today
    assert "Answer:" in r["reply"] and r["state"]["i"] == 2
    r = chat(api, uid, "completely wrong banana", r["state"])
    assert "Not quite" in r["reply"]
    r = chat(api, uid, "stop", r["state"])
    assert "Quiz stopped" in r["reply"] and r["state"] is None


def test_bot_quiz_can_be_interrupted_by_a_command(api):
    uid = demo_user(api)
    st = chat(api, uid, "quiz me")["state"]
    r = chat(api, uid, "what's due for review", st)
    assert r["intent"] == "due_reviews" and r["reply"].startswith("Leaving the quiz") and r["state"] is None


def test_bot_quiz_finishes_with_a_summary(api):
    uid = demo_user(api)
    r = chat(api, uid, "test me")
    st, n = r["state"], r["state"]["total"]
    while st:
        r = chat(api, uid, "skip", st)
        st = r["state"]
    assert "Quiz finished" in r["reply"] or "Quiz stopped" in r["reply"]
    assert chat(api, user(api, "Empty"), "quiz me")["state"] is None


def test_bot_explains_concepts_and_tips(api):
    uid = demo_user(api)
    r = chat(api, uid, "explain normalization")
    assert "Normalization" in r["reply"] and "redundancy" in r["reply"]
    assert "queue" in chat(api, uid, "what does BFS use")["reply"].lower() or "Breadth" in chat(api, uid, "what is bfs")["reply"]
    assert "Dijkstra" in chat(api, uid, "what is dijkstra's algorithm")["reply"] and "non-negative" in chat(api, uid, "explain dijkstra")["reply"]
    assert "Pomodoro" in chat(api, uid, "what is the pomodoro technique")["reply"]
    assert "don't have notes" in chat(api, uid, "explain quantum chromodynamics")["reply"]


def test_bot_planning_readiness_and_progress(api):
    uid = demo_user(api)
    r = chat(api, uid, "what should i study today")
    assert r["intent"] == "plan_today" and r["items"] and "min" in r["items"][0]["sub"]
    assert len(chat(api, uid, "show my weekly plan")["items"]) == 7
    r = chat(api, uid, "how ready am i for dsa")
    assert "Data Structures and Algorithms" in r["reply"] and "%" in r["reply"]
    assert "Hash Tables" in chat(api, uid, "how well do i know hash tables")["reply"]
    assert chat(api, uid, "what are my weakest topics")["items"]
    assert chat(api, uid, "when is my next exam")["items"]
    assert chat(api, uid, "what's due for review")["intent"] == "due_reviews"
    r = chat(api, uid, "how many hours did i study this week")
    assert r["intent"] == "progress" and len(r["items"]) == 4


def test_bot_undo_and_smalltalk_and_safety(api):
    uid = demo_user(api)
    chat(api, uid, "i studied trees for 20 minutes")
    n = len(api.get(f"/sessions/{uid}", params={"days": 1}).json())
    assert "Removed your last session" in chat(api, uid, "undo that")["reply"]
    assert len(api.get(f"/sessions/{uid}", params={"days": 1}).json()) == n - 1
    assert chat(api, uid, "hello")["intent"] == "greet" and chat(api, uid, "thanks")["intent"] == "thanks"
    assert chat(api, uid, "tell me a joke")["reply"]
    r = chat(api, uid, "i'm so stressed and tired")
    assert r["intent"] == "motivation" and "One step" in r["reply"]
    r = chat(api, uid, "i want to kill myself")
    assert r["intent"] == "crisis" and "988" in r["reply"] and "emergency" in r["reply"]
    assert chat(api, uid, "blorp zxqv")["intent"] == "fallback"
    assert api.post("/chat", json={"user_id": 9999, "message": "hi"}).status_code == 404


def test_bot_slot_can_be_cancelled_or_interrupted(api):
    uid = demo_user(api)
    r = chat(api, uid, "i studied for 30 minutes")
    assert r["state"]
    assert "cancelled" in chat(api, uid, "never mind", r["state"])["reply"]
    r = chat(api, uid, "i studied for 30 minutes")
    r2 = chat(api, uid, "what are the rules", r["state"])
    assert r2["intent"] == "rules"


# ===================================================================== migration
def test_old_v1_database_is_migrated(tmp_path):
    from app.db import connect, init_db
    path = str(tmp_path / "v1.db")
    c = sqlite3.connect(path)
    c.executescript("CREATE TABLE profiles (id INTEGER PRIMARY KEY, name TEXT NOT NULL, daily_minutes INTEGER NOT NULL DEFAULT 90, weekly_goal_hours REAL NOT NULL DEFAULT 10, created_at TEXT DEFAULT (datetime('now')));"
                    "CREATE TABLE courses (id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT, color TEXT, exam_date TEXT, created_at TEXT);"
                    "CREATE TABLE topics (id INTEGER PRIMARY KEY, course_id INTEGER, user_id INTEGER, name TEXT, weight INTEGER, confidence INTEGER, created_at TEXT);"
                    "CREATE TABLE sessions (id INTEGER PRIMARY KEY, user_id INTEGER, topic_id INTEGER, date TEXT, minutes INTEGER, kind TEXT, score INTEGER, created_at TEXT);"
                    "INSERT INTO profiles (name) VALUES ('Old user');")
    c.commit(); c.close()
    init_db(path)
    conn = connect(path)
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(sessions)")}
    tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "note" in cols and {"tasks", "decks", "cards"} <= tables
    assert conn.execute("SELECT name FROM profiles").fetchone()["name"] == "Old user"
    init_db(path)   # idempotent
