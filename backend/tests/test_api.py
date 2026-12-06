import pytest
from datetime import date, timedelta
from fastapi.testclient import TestClient

from app import readiness as rd
from app.main import app


@pytest.fixture()
def api():
    with TestClient(app) as c:
        yield c


def user(api, minutes=90):
    return api.post("/profiles", json={"name": "Test", "daily_minutes": minutes, "weekly_goal_hours": 8}).json()["id"]


def course_with_topics(api, uid, exam_in=10, names=("Alpha", "Beta", "Gamma")):
    cid = api.post("/courses", json={"user_id": uid, "name": "Course A", "exam_date": (date.today() + timedelta(days=exam_in)).isoformat()}).json()["id"]
    ids = [api.post("/topics", json={"user_id": uid, "course_id": cid, "name": n, "weight": 3, "confidence": 3}).json()["id"] for n in names]
    return cid, ids


def test_model_is_monotonic_and_sensible():
    base = dict(confidence=3, quiz_avg=60, minutes=300, days_since=5, reviews=6)
    r = lambda **k: rd.predict([rd.feature_row(**{**base, **k})])[0]
    assert r(confidence=5) >= r(confidence=1) and r(quiz_avg=90) > r(quiz_avg=30)
    assert r(minutes=900) > r(minutes=60) and r(days_since=1) > r(days_since=40) and r(reviews=20) >= r(reviews=1)
    fresh = rd.predict([rd.feature_row(3, None, 0, 60, 0)])[0]
    strong = rd.predict([rd.feature_row(4, 88, 900, 1, 20)])[0]
    assert fresh < 25 and strong > 75 and all(0 <= x <= 100 for x in (fresh, strong))


def test_exam_status_curve():
    assert rd.exam_status(70, 3)["status"] == "behind" or rd.exam_status(70, 3)["status"] == "on track"
    assert rd.exam_status(20, 3)["status"] == "at risk"
    assert rd.exam_status(60, 28)["status"] == "on track"


def test_topics_sessions_and_readiness_change(api):
    uid = user(api)
    cid, (a, b, c) = course_with_topics(api, uid)
    t = {x["name"]: x for x in api.get(f"/topics/{uid}").json()}
    assert t["Alpha"]["started"] is False and t["Alpha"]["readiness"] < 30
    r = api.post("/sessions", json={"user_id": uid, "topic_id": a, "minutes": 45, "kind": "study"}).json()
    assert r["readiness_after"] > r["readiness_before"]
    good = api.post("/sessions", json={"user_id": uid, "topic_id": b, "minutes": 20, "kind": "quiz", "score": 95}).json()
    bad = api.post("/sessions", json={"user_id": uid, "topic_id": c, "minutes": 20, "kind": "quiz", "score": 25}).json()
    assert good["readiness_after"] > bad["readiness_after"]
    assert api.post("/sessions", json={"user_id": uid, "topic_id": a, "minutes": 20, "kind": "quiz"}).status_code == 422
    assert api.post("/sessions", json={"user_id": uid, "topic_id": a, "minutes": 20, "date": (date.today() + timedelta(days=2)).isoformat()}).status_code == 422
    assert api.post("/sessions", json={"user_id": uid, "topic_id": a, "minutes": 2}).status_code == 422
    other = user(api)
    assert api.post("/sessions", json={"user_id": other, "topic_id": a, "minutes": 30}).status_code == 404
    assert api.patch(f"/topics/{a}", json={"user_id": other, "confidence": 5}).status_code == 404
    assert api.patch(f"/topics/{a}", json={"user_id": uid, "confidence": 5}).status_code == 200


def test_plan_prioritises_weak_urgent_topics_and_respects_time(api):
    uid = user(api, 60)
    cid, (a, b, c) = course_with_topics(api, uid, exam_in=6)
    far = api.post("/courses", json={"user_id": uid, "name": "Far course", "exam_date": (date.today() + timedelta(days=60)).isoformat()}).json()["id"]
    f1 = api.post("/topics", json={"user_id": uid, "course_id": far, "name": "Distant topic", "weight": 3}).json()["id"]
    for _ in range(4):
        api.post("/sessions", json={"user_id": uid, "topic_id": a, "minutes": 60, "kind": "study"})
    api.post("/sessions", json={"user_id": uid, "topic_id": a, "minutes": 20, "kind": "quiz", "score": 90})
    p = api.get(f"/plan/{uid}", params={"days": 7}).json()
    assert len(p["days"]) == 7
    for d in p["days"]:
        assert d["total_minutes"] <= 60 and sum(i["minutes"] for i in d["items"]) == d["total_minutes"]
    today = [i["topic"] for i in p["days"][0]["items"]]
    assert today and today[0] in ("Beta", "Gamma") and "Distant topic" not in today[:1]
    assert any("exam in" in i["reason"] for i in p["days"][0]["items"])
    seen = {i["topic"] for d in p["days"] for i in d["items"]}
    assert {"Beta", "Gamma"} <= seen


def test_finished_exams_leave_the_plan_and_due_list_works(api):
    uid = user(api)
    cid, (a, b, c) = course_with_topics(api, uid, exam_in=10)
    api.post("/sessions", json={"user_id": uid, "topic_id": a, "minutes": 30, "date": (date.today() - timedelta(days=9)).isoformat()})
    due = api.get(f"/plan/{uid}").json()["due"]
    assert due and due[0]["topic"] == "Alpha" and due[0]["overdue_days"] >= 1
    past = (date.today() - timedelta(days=1)).isoformat()
    assert api.patch(f"/courses/{cid}", json={"user_id": uid, "exam_date": past}).status_code == 422   # R4: can't be set in the past
    from app.db import connect
    conn = connect(); conn.execute("UPDATE courses SET exam_date=? WHERE id=?", (past, cid)); conn.commit(); conn.close()   # time passes
    plan = api.get(f"/plan/{uid}").json()["days"]
    assert all(not d["items"] for d in plan)
    c0 = api.get(f"/courses/{uid}").json()[0]
    assert c0["exam"]["status"] == "finished"
    assert api.delete(f"/courses/{cid}", params={"user_id": uid}).status_code == 200
    assert api.get(f"/topics/{uid}").json() == []


def test_demo_dashboard_and_analytics(api):
    uid = user(api)
    made = api.post(f"/demo/{uid}").json()
    assert made == {"courses": 3, "topics": 18, "sessions": api.get(f"/analytics/{uid}").json()["totals"]["sessions"], "tasks": 6, "cards": 32}
    assert api.post(f"/demo/{uid}").status_code == 409
    d = api.get(f"/dashboard/{uid}").json()
    assert d["has_content"] and 0 < d["overall_readiness"] < 100 and d["streak"] >= 1 and len(d["exams"]) == 3 and d["today_plan"]["items"]
    assert d["exams"][0]["days_left"] <= d["exams"][1]["days_left"]
    assert d["today_plan"]["total_minutes"] <= d["daily_minutes"]
    a = api.get(f"/analytics/{uid}").json()
    assert len(a["daily"]) == 14 and len(a["trend"]) == 8 and a["trend"][-1]["readiness"] is not None and a["by_course"]
    assert a["trend"][-1]["readiness"] > (a["trend"][0]["readiness"] or 0) - 1
    topics = api.get(f"/topics/{uid}").json()
    assert len(topics) == 18 and max(t["readiness"] for t in topics) > min(t["readiness"] for t in topics) + 15
    s = api.get(f"/sessions/{uid}", params={"days": 7}).json()
    assert s and s[0]["date"] >= s[-1]["date"]
    assert api.delete(f"/sessions/{s[0]['id']}", params={"user_id": uid}).status_code == 200
    assert api.get("/dashboard/9999").status_code == 404


def test_empty_account_is_safe(api):
    uid = user(api)
    assert api.get(f"/dashboard/{uid}").json()["has_content"] is False
    assert api.get(f"/plan/{uid}").json()["days"][0]["items"] == []
    assert api.get(f"/analytics/{uid}").json()["trend"][-1]["readiness"] is None
    assert api.patch(f"/profiles/{uid}", json={"daily_minutes": 120}).json()["daily_minutes"] == 120
