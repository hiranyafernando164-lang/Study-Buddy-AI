import { useCallback, useEffect, useState } from "react";
import { api, OFFLINE } from "./api";
import { CourseDialog, SessionDialog, TaskDialog, TopicDialog } from "./dialogs";
import { Courses, Today, Plan, Welcome } from "./pages1";
import { Flashcards, Focus, Tasks } from "./pages2";
import { Bot, HELLO, Progress, Settings } from "./pages3";
import { Banner, Icon, Logo, NAV, Toast } from "./ui";

const read = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } };
const save = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* ignore */ } };
const EMPTY = { dash: null, plan: null, courses: null, topics: null, analytics: null, sessions: null, tasks: null, decks: null, profile: null };

export default function App() {
  const [user, setUser] = useState(() => read("sb_user", null));
  const [tab, setTab] = useState(() => read("sb_tab", "today"));
  const [d, setD] = useState(EMPTY);
  const [rules, setRules] = useState([]);
  const [info, setInfo] = useState(null);
  const [dlg, setDlg] = useState(null);
  const [error, setError] = useState("");
  const [offline, setOffline] = useState(false);
  const [toast, setToast] = useState("");
  const [msgs, setMsgs] = useState([HELLO]);
  const [botState, setBotState] = useState(null);

  const signOut = useCallback(() => { try { localStorage.removeItem("sb_user"); } catch { /* ignore */ } setUser(null); setD(EMPTY); setMsgs([HELLO]); setBotState(null); }, []);
  const fail = useCallback((e) => {
    if (e.status === 404 && /Profile not found/.test(e.message)) return signOut();
    if (e.name === "TypeError") return setOffline(true);
    setError(e.detail || "Something went wrong. Please try again.");
  }, [signOut]);
  const goTab = (t) => { setTab(t); save("sb_tab", t); window.scrollTo({ top: 0 }); };
  const say = (m) => setToast(m);

  const uid = user?.id;
  const load = useCallback(() => {
    if (!uid) return;
    Promise.all([api.dashboard(uid), api.plan(uid), api.courses(uid), api.topics(uid), api.analytics(uid), api.sessions(uid), api.tasks(uid), api.decks(uid), api.profile(uid)])
      .then(([dash, plan, courses, topics, analytics, sessions, tasks, decks, profile]) => { setD({ dash, plan, courses, topics, analytics, sessions, tasks, decks, profile }); setOffline(false); }).catch(fail);
  }, [uid, fail]);
  useEffect(load, [load]);
  useEffect(() => { api.rules().then(setRules).catch(() => {}); api.chatInfo().then(setInfo).catch(() => {}); }, []);
  useEffect(() => { if (!offline) return; const t = setInterval(load, 6000); return () => clearInterval(t); }, [offline, load]);
  useEffect(() => { if (!toast) return; const t = setTimeout(() => setToast(""), 3200); return () => clearTimeout(t); }, [toast]);

  const create = async (p, demo) => {
    try {
      const u = await api.createProfile(p);
      if (demo) await api.demo(u.id);
      const mini = { id: u.id, name: u.name }; save("sb_user", mini); setUser(mini); setError(""); setOffline(false);
    } catch (e) { e.name === "TypeError" ? setError(OFFLINE) : fail(e); }
  };
  const run = (fn, msg) => async (...a) => { try { await fn(...a); if (msg) say(typeof msg === "function" ? msg(...a) : msg); load(); } catch (e) { fail(e); } };

  // Dialog savers: they throw, so the dialog can show the rule or validation message next to the form.
  const saveSession = (s) => async (p) => {
    if (s) { await api.editSession(s.id, { user_id: uid, ...p }); say("Session updated"); }
    else { const r = await api.log({ user_id: uid, ...p }); say(`${r.topic}: readiness ${r.readiness_before}% to ${r.readiness_after}%`); }
    load();
  };
  const logFromTimer = async (p) => { const r = await api.log({ user_id: uid, ...p }); load(); return r; };
  const saveCourse = (c) => async (p) => { c ? await api.editCourse(c.id, { user_id: uid, ...p }) : await api.addCourse({ user_id: uid, name: p.name, exam_date: p.exam_date, color: p.color }); say(c ? "Course updated" : "Course added"); load(); };
  const saveTopic = (t) => async (p) => { t ? await api.editTopic(t.id, { user_id: uid, ...p }) : await api.addTopic({ user_id: uid, ...p }); say(t ? "Topic updated" : "Topic added"); load(); };
  const saveTask = (t) => async (p) => { t ? await api.editTask(t.id, { user_id: uid, ...p }) : await api.addTask({ user_id: uid, title: p.title, due_date: p.due_date, priority: p.priority, est_minutes: p.est_minutes, course_id: p.course_id }); say(t ? "Task updated" : "Task added"); load(); };

  const delCourse = (c) => window.confirm(`Delete "${c.name}"? Its topics and logged sessions will be deleted too.`) && run(() => api.removeCourse(c.id, uid), "Course deleted")();
  const delTopic = (t) => window.confirm(`Delete "${t.name}" and its sessions?`) && run(() => api.removeTopic(t.id, uid), "Topic deleted")();
  const toggleTask = run((t) => api.editTask(t.id, { user_id: uid, done: !t.done }), (t) => (t.done ? "Task reopened" : "Task completed"));
  const delTask = run((t) => api.removeTask(t.id, uid), "Task deleted");
  const delSession = run((s) => api.removeSession(s.id, uid), "Session deleted");
  const saveProfile = async (p) => { const r = await api.updateProfile(uid, p); const mini = { id: uid, name: r.name }; save("sb_user", mini); setUser(mini); say("Settings saved"); load(); };
  const deleteAccount = async () => {
    if (!window.confirm("Delete your account and everything in it? This cannot be undone.")) return;
    try { await api.deleteProfile(uid); signOut(); } catch (e) { fail(e); }
  };
  const onBotActions = () => load();

  if (!user) return <><main><Welcome onCreate={create} error={error} /></main><Toast message={toast} /></>;
  const topics = d.topics || [];
  const openLog = (preset) => (topics.length ? setDlg({ type: "session", preset: preset || {} }) : (setToast("Add a course and a topic first"), goTab("courses")));
  return (
    <div className="shell">
      <aside className="side">
        <Logo light />
        <nav aria-label="Sections">{NAV.map(([k, l, ic]) => <button key={k} className={tab === k ? "nav on" : "nav"} aria-current={tab === k ? "page" : undefined} onClick={() => goTab(k)}><Icon name={ic} size={19} /><span>{l}</span></button>)}</nav>
        <div className="side-user"><span className="avatar" aria-hidden="true">{user.name.slice(0, 1).toUpperCase()}</span><div><b>{user.name}</b><button className="link" onClick={signOut}>Switch profile</button></div></div>
      </aside>
      <main className="main" key={tab}>
        {offline && <Banner onClose={() => setOffline(false)}>{OFFLINE}</Banner>}
        {error && <Banner onClose={() => setError("")}>{error}</Banner>}
        {tab === "today" && <Today user={user} d={d.dash} tasks={d.tasks} onLog={openLog} onToggleTask={toggleTask} go={goTab} />}
        {tab === "plan" && <Plan plan={d.plan} onLog={openLog} />}
        {tab === "courses" && <Courses courses={d.courses} topics={d.topics} onAddCourse={() => setDlg({ type: "course" })} onEditCourse={(c) => setDlg({ type: "course", course: c })} onDeleteCourse={delCourse}
          onAddTopic={(cid) => setDlg({ type: "topic", courseId: cid })} onEditTopic={(t) => setDlg({ type: "topic", topic: t })} onDeleteTopic={delTopic}
          onConfidence={run((t, n) => api.editTopic(t.id, { user_id: uid, confidence: n }))} onLog={openLog} />}
        {tab === "tasks" && <Tasks tasks={d.tasks} onAdd={() => setDlg({ type: "task" })} onEdit={(t) => setDlg({ type: "task", task: t })} onDelete={delTask} onToggle={toggleTask} />}
        {tab === "cards" && <Flashcards uid={uid} decks={d.decks} courses={d.courses} reload={load} toast={say} fail={fail} />}
        {tab === "focus" && <Focus topics={d.topics} onLog={logFromTimer} toast={say} />}
        {tab === "progress" && <Progress a={d.analytics} sessions={d.sessions || []} onLog={openLog} onEdit={(s) => setDlg({ type: "session", session: s })} onDelete={delSession} />}
        {tab === "bot" && <Bot uid={uid} msgs={msgs} setMsgs={setMsgs} state={botState} setState={setBotState} onActions={onBotActions} info={info} />}
        {tab === "settings" && <Settings user={user} profile={d.profile} rules={rules} onSave={saveProfile} onDelete={deleteAccount} onSwitch={signOut} />}
      </main>
      {dlg?.type === "session" && topics.length > 0 && <SessionDialog topics={topics} session={dlg.session} preset={dlg.preset} onSave={saveSession(dlg.session)} onClose={() => setDlg(null)} />}
      {dlg?.type === "course" && <CourseDialog course={dlg.course} onSave={saveCourse(dlg.course)} onClose={() => setDlg(null)} />}
      {dlg?.type === "topic" && d.courses && <TopicDialog topic={dlg.topic} courses={d.courses} courseId={dlg.courseId} onSave={saveTopic(dlg.topic)} onClose={() => setDlg(null)} />}
      {dlg?.type === "task" && <TaskDialog task={dlg.task} courses={d.courses || []} onSave={saveTask(dlg.task)} onClose={() => setDlg(null)} />}
      <Toast message={toast} />
    </div>
  );
}
