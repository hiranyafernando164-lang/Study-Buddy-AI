import { useState } from "react";
import { Banner, DeskArt, Empty, fmtDate, Heatmap, Icon, Logo, mins, Ring, Stars, tone, rel } from "./ui";

/* ------------------------------------------------------------------ welcome */
export function Welcome({ onCreate, error }) {
  const [name, setName] = useState("");
  const [minutes, setMinutes] = useState(90);
  const [goal, setGoal] = useState(10);
  const [busy, setBusy] = useState(false);
  const go = (demo) => async (e) => { e.preventDefault(); setBusy(true); try { await onCreate({ name: name.trim(), daily_minutes: Number(minutes), weekly_goal_hours: Number(goal) }, demo); } finally { setBusy(false); } };
  return (
    <div className="welcome">
      <header className="welcome-top"><Logo /></header>
      <section className="welcome-grid">
        <div>
          <p className="kicker">Plan · Practise · Pass</p>
          <h1>Study with a plan, <mark>not a panic.</mark></h1>
          <p className="lede">StudyBuddy tracks what you study, tells you how ready you are for every topic, schedules your week around your exams, keeps your deadlines and flashcards, and has an assistant you can just talk to.</p>
          <form className="card form" onSubmit={go(true)}>
            <label>Your name<input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Alex Morgan" autoFocus /></label>
            <div className="grid2">
              <label>Study time per day<select value={minutes} onChange={(e) => setMinutes(e.target.value)}>{[30, 60, 90, 120, 180, 240].map((m) => <option key={m} value={m}>{mins(m)}</option>)}</select></label>
              <label>Weekly goal (hours)<input type="number" min="1" max="80" value={goal} onChange={(e) => setGoal(e.target.value)} /></label>
            </div>
            {error && <Banner>{error}</Banner>}
            <button className="btn primary" disabled={!name.trim() || busy}>{busy ? "Setting up…" : "Start with demo courses"}</button>
            <button type="button" className="btn ghost" disabled={!name.trim() || busy} onClick={go(false)}>Start from scratch</button>
            <p className="hint">The demo adds three courses, six weeks of history, tasks and starter flashcard decks.</p>
          </form>
        </div>
        <DeskArt />
      </section>
    </div>
  );
}

/* ------------------------------------------------------------------ today */
export function Today({ user, d, tasks, onLog, onToggleTask, go }) {
  if (!d) return <div className="skeleton tall" />;
  if (!d.has_content) return (
    <div className="stack"><h1 className="page-title">Welcome, {user.name.split(" ")[0]}</h1>
      <section className="card"><Empty kind="courses" title="Start by adding a course" action={<button className="btn primary" onClick={() => go("courses")}><Icon name="plus" size={16} />Add a course</button>}>Add your courses and topics, then log what you study. Or ask StudyBot: "add course Physics".</Empty></section></div>
  );
  const hour = new Date().getHours();
  const hi = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  const pct = d.goal_hours ? Math.min(100, Math.round((100 * d.week_hours) / d.goal_hours)) : 0;
  return (
    <div className="stack">
      <div className="page-head"><div><p className="kicker">{new Date().toLocaleDateString("en", { weekday: "long", day: "numeric", month: "long" })}</p><h1 className="page-title">{hi}, {user.name.split(" ")[0]}</h1></div>
        <button className="btn primary" onClick={() => onLog()}><Icon name="plus" size={16} />Log a session</button></div>

      <div className="stats">
        <div className="stat s-yellow"><Ring value={d.overall_readiness} size={74} /><div><small>Overall readiness</small><b>{d.overall_readiness >= 70 ? "Looking strong" : d.overall_readiness >= 40 ? "Getting there" : "Needs work"}</b></div></div>
        <div className="stat s-coral"><span className="stat-ic"><Icon name="flame" size={26} /></span><div><small>Study streak</small><b>{d.streak} day{d.streak !== 1 ? "s" : ""}</b></div></div>
        <div className="stat s-mint"><div className="grow"><small>This week</small><b>{d.week_hours}h <span>of {d.goal_hours}h</span></b><div className="bar"><i style={{ width: `${pct}%` }} /></div></div></div>
        <button className="stat s-lilac click" onClick={() => go("cards")}><span className="stat-ic"><Icon name="cards" size={26} /></span><div><small>Flashcards due</small><b>{d.cards_due}</b></div></button>
      </div>

      <div className="cols">
        <section className="card"><div className="card-head"><h3>Today's plan</h3><span className="muted">{mins(d.today_plan.total_minutes)} planned</span></div>
          {d.today_plan.items.length === 0 ? <p className="muted pad">Nothing urgent. A light review is plenty today.</p> : (
            <ul className="list">{d.today_plan.items.map((it) => (
              <li key={it.topic_id} className={it.done ? "done" : ""}>
                <i className="dot" style={{ background: it.color }} />
                <div className="grow"><strong>{it.topic}</strong><small>{it.course} · {it.reason}</small></div>
                <span className={`kind ${it.kind.toLowerCase()}`}>{it.kind}</span><span className="muted">{it.minutes}m</span>
                {it.done ? <span className="tick"><Icon name="check" size={16} /></span> : <button className="btn mini" onClick={() => onLog({ topic_id: it.topic_id, minutes: it.minutes, kind: it.kind === "Quiz" ? "quiz" : "study" })}>Log</button>}
              </li>))}</ul>)}
        </section>
        <section className="card"><div className="card-head"><h3>Deadlines</h3><button className="link" onClick={() => go("tasks")}>All tasks ({d.open_tasks})</button></div>
          {d.tasks.length === 0 ? <p className="muted pad">No deadlines in the next week.</p> : (
            <ul className="list">{d.tasks.map((t) => (
              <li key={t.id}>
                <button className="check" onClick={() => onToggleTask(t)} aria-label={`Mark ${t.title} done`} />
                <div className="grow"><strong>{t.title}</strong><small>{t.course || "General"} · {fmtDate(t.due_date)}</small></div>
                <span className={`chip ${t.days_left <= 1 ? "lo" : t.days_left <= 3 ? "mid" : "hi"}`}>{rel(t.days_left)}</span>
              </li>))}</ul>)}
        </section>
      </div>

      <div className="cols three">
        <section className="card"><h3>Exams</h3>
          {d.exams.length === 0 ? <p className="muted pad">No exam dates set.</p> : <ul className="list">{d.exams.map((c) => (
            <li key={c.id}><Ring value={c.readiness} size={46} stroke={6} /><div className="grow"><strong>{c.name}</strong><small>{c.days_left === 0 ? "Today" : `${c.days_left} days left`}</small></div><span className={`chip ${c.exam.status === "on track" ? "hi" : c.exam.status === "behind" ? "mid" : "lo"}`}>{c.exam.status}</span></li>))}</ul>}
        </section>
        <section className="card"><div className="card-head"><h3>Due for review</h3></div>
          {d.due.length === 0 ? <p className="muted pad">All caught up.</p> : <ul className="list">{d.due.map((r) => (
            <li key={r.topic_id}><i className="dot" style={{ background: r.color }} /><div className="grow"><strong>{r.topic}</strong><small>{r.overdue_days > 0 ? `${r.overdue_days}d overdue` : "due today"}</small></div><span className={`chip ${tone(r.readiness)}`}>{r.readiness}%</span></li>))}</ul>}
        </section>
        <section className="card"><h3>Last 12 weeks</h3><Heatmap days={d.heatmap} /><p className="muted small">Darker squares are longer study days.</p></section>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ plan */
export function Plan({ plan, onLog }) {
  if (!plan) return <div className="skeleton tall" />;
  const total = plan.days.reduce((n, x) => n + x.total_minutes, 0);
  return (
    <div className="stack">
      <div><h1 className="page-title">Weekly plan</h1><p className="sub">{mins(total)} over seven days. Weak and urgent topics come first, and every session says why it was chosen.</p></div>
      {plan.days.map((day, i) => (
        <section key={day.date} className="card day">
          <div className="day-head"><h3>{i === 0 ? "Today" : i === 1 ? "Tomorrow" : fmtDate(day.date, { weekday: "long" })}</h3><span className="muted">{fmtDate(day.date)} · {mins(day.total_minutes)}</span></div>
          {day.items.length === 0 ? <p className="muted">Rest day, nothing scheduled.</p> : (
            <ul className="list">{day.items.map((it) => (
              <li key={it.topic_id} className={it.done ? "done" : ""}>
                <i className="dot" style={{ background: it.color }} /><div className="grow"><strong>{it.topic}</strong><small>{it.course} · {it.reason}</small></div>
                <span className={`kind ${it.kind.toLowerCase()}`}>{it.kind}</span><span className="muted">{it.minutes}m</span>
                {i === 0 && !it.done && <button className="btn mini" onClick={() => onLog({ topic_id: it.topic_id, minutes: it.minutes, kind: it.kind === "Quiz" ? "quiz" : "study" })}>Log</button>}
                {it.done && <span className="tick"><Icon name="check" size={16} /></span>}
              </li>))}</ul>)}
        </section>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------ courses */
export function Courses({ courses, topics, onAddCourse, onEditCourse, onDeleteCourse, onAddTopic, onEditTopic, onDeleteTopic, onConfidence, onLog }) {
  if (!courses || !topics) return <div className="skeleton tall" />;
  return (
    <div className="stack">
      <div className="page-head"><div><h1 className="page-title">Courses and topics</h1><p className="sub">Your exams and what is in them. Importance and confidence feed the readiness model.</p></div>
        <button className="btn primary" onClick={onAddCourse}><Icon name="plus" size={16} />Add course</button></div>
      {courses.length === 0 && <section className="card"><Empty kind="courses" title="No courses yet" action={<button className="btn primary" onClick={onAddCourse}>Add your first course</button>}>Create a course, then add the topics it covers.</Empty></section>}
      {courses.map((c) => {
        const ts = topics.filter((t) => t.course_id === c.id);
        return (
          <section key={c.id} className="card course" style={{ "--c": c.color }}>
            <header>
              <Ring value={c.readiness} size={58} stroke={7} />
              <div className="grow"><h3>{c.name}</h3><small>{c.days_left == null ? "No exam date" : c.days_left < 0 ? "Exam finished" : `Exam ${fmtDate(c.exam_date)} · ${c.days_left} days`} · {c.topics} topic{c.topics !== 1 ? "s" : ""}</small></div>
              {c.exam && c.exam.status !== "finished" && <span className={`chip ${c.exam.status === "on track" ? "hi" : c.exam.status === "behind" ? "mid" : "lo"}`}>{c.exam.status}</span>}
              <button className="icon-btn" onClick={() => onEditCourse(c)} aria-label={`Edit ${c.name}`}><Icon name="edit" size={16} /></button>
              <button className="icon-btn" onClick={() => onDeleteCourse(c)} aria-label={`Delete ${c.name}`}><Icon name="trash" size={16} /></button>
            </header>
            {ts.length === 0 ? <p className="muted pad">No topics yet.</p> : (
              <div className="trows">{ts.map((t) => (
                <div key={t.id} className="trow">
                  <div className="grow"><strong>{t.name}</strong><small>{t.started ? `${t.hours}h studied` : "Not started"}{t.quiz_avg != null ? ` · quiz avg ${t.quiz_avg}%` : ""}</small></div>
                  <div className="meter" title={`${t.readiness}% ready`}><i className={tone(t.readiness)} style={{ width: `${t.readiness}%` }} /></div><b className={`pct ${tone(t.readiness)}`}>{t.readiness}%</b>
                  <Stars value={t.confidence} onChange={(n) => onConfidence(t, n)} label={`Confidence in ${t.name}`} />
                  <button className="btn mini" onClick={() => onLog({ topic_id: t.id })}>Log</button>
                  <button className="icon-btn" onClick={() => onEditTopic(t)} aria-label={`Edit ${t.name}`}><Icon name="edit" size={16} /></button>
                  <button className="icon-btn" onClick={() => onDeleteTopic(t)} aria-label={`Delete ${t.name}`}><Icon name="trash" size={16} /></button>
                </div>))}</div>)}
            <button className="link add" onClick={() => onAddTopic(c.id)}><Icon name="plus" size={14} />Add topic</button>
          </section>
        );
      })}
    </div>
  );
}
