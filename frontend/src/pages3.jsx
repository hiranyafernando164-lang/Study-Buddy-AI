import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { Banner, Empty, ErrorLine, fmtDate, Icon, Logo, mins, Ring, tone } from "./ui";

/* ------------------------------------------------------------------ progress */
function Bars({ daily, goal }) {
  const W = 560, H = 190, pad = 26, max = Math.max(60, ...daily.map((d) => d.minutes), (goal * 60) / 7) * 1.1, bw = (W - pad * 2) / daily.length;
  const y = (v) => H - 26 - ((H - 44) * v) / max;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label="Study minutes per day for the last 14 days">
      <line x1={pad} x2={W - pad} y1={y((goal * 60) / 7)} y2={y((goal * 60) / 7)} className="goal-line" /><text x={W - pad} y={y((goal * 60) / 7) - 5} textAnchor="end" className="cl">daily goal pace</text>
      {daily.map((d, i) => <g key={d.date}><rect x={pad + i * bw + 4} y={y(d.minutes)} width={bw - 8} height={Math.max(2, H - 26 - y(d.minutes))} rx="5" className={i === daily.length - 1 ? "bar today" : "bar"}><title>{`${fmtDate(d.date)}: ${mins(d.minutes)}`}</title></rect>
        {i % 2 === 1 && <text x={pad + i * bw + bw / 2} y={H - 8} textAnchor="middle" className="cl">{new Date(d.date + "T12:00:00").toLocaleDateString("en", { weekday: "narrow" })}</text>}</g>)}
    </svg>
  );
}
function Trend({ trend }) {
  const pts = trend.filter((t) => t.readiness != null);
  if (pts.length < 2) return <p className="muted pad">Study for a couple of weeks to see a trend.</p>;
  const W = 560, H = 190, pad = 30, x = (i) => pad + ((W - pad * 2) * i) / (trend.length - 1), y = (v) => H - 28 - ((H - 50) * v) / 100;
  const line = trend.map((t, i) => (t.readiness == null ? null : `${x(i)},${y(t.readiness)}`)).filter(Boolean).join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label="Weekly readiness trend">
      {[0, 50, 100].map((v) => <g key={v}><line x1={pad} x2={W - pad} y1={y(v)} y2={y(v)} className="grid" /><text x={pad - 6} y={y(v) + 4} textAnchor="end" className="cl">{v}</text></g>)}
      <polyline points={line} className="tline" />{trend.map((t, i) => t.readiness != null && <circle key={i} cx={x(i)} cy={y(t.readiness)} r="5" className="tdot"><title>{`${fmtDate(t.date)}: ${t.readiness}%`}</title></circle>)}
      {trend.map((t, i) => i % 2 === 0 && <text key={i} x={x(i)} y={H - 8} textAnchor="middle" className="cl">{fmtDate(t.date)}</text>)}
    </svg>
  );
}

export function Progress({ a, sessions, onLog, onEdit, onDelete }) {
  if (!a) return <div className="skeleton tall" />;
  const maxC = Math.max(1, ...a.by_course.map((c) => c.minutes));
  return (
    <div className="stack">
      <div className="page-head"><div><h1 className="page-title">Progress</h1><p className="sub">{a.totals.sessions} sessions · {a.totals.hours} hours{a.totals.avg_quiz != null ? ` · quiz average ${a.totals.avg_quiz}%` : ""}</p></div>
        <button className="btn primary" onClick={() => onLog()}><Icon name="plus" size={16} />Log a session</button></div>
      <div className="cols"><section className="card"><h3>Study time, last 14 days</h3><Bars daily={a.daily} goal={a.goal_hours} /></section><section className="card"><h3>Readiness trend</h3><Trend trend={a.trend} /></section></div>
      <div className="cols">
        <section className="card"><h3>Time by course, last 30 days</h3>{a.by_course.length === 0 ? <p className="muted pad">No sessions yet.</p> : <ul className="hbars">{a.by_course.map((c) => <li key={c.course}><span>{c.course}</span><div className="meter"><i style={{ width: `${(100 * c.minutes) / maxC}%`, background: c.color }} /></div><b>{mins(c.minutes)}</b></li>)}</ul>}</section>
        <section className="card"><h3>Recent sessions</h3>
          {sessions.length === 0 ? <Empty kind="sessions" title="No sessions yet">Log your first session to start tracking.</Empty> : (
            <ul className="list sess">{sessions.slice(0, 25).map((s) => (
              <li key={s.id}><i className="dot" style={{ background: s.color }} /><div className="grow"><strong>{s.topic}</strong><small>{fmtDate(s.date)} · {s.course}{s.note ? ` · ${s.note}` : ""}</small></div>
                <span className={`kind ${s.kind}`}>{s.kind === "quiz" ? `Quiz ${s.score}%` : "Study"}</span><span className="muted">{mins(s.minutes)}</span>
                <button className="icon-btn" onClick={() => onEdit(s)} aria-label={`Edit session ${s.topic} ${s.date}`}><Icon name="edit" size={16} /></button>
                <button className="icon-btn" onClick={() => onDelete(s)} aria-label={`Delete session ${s.topic} ${s.date}`}><Icon name="trash" size={16} /></button></li>))}</ul>)}
        </section>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ StudyBot */
const HELLO = { role: "bot", reply: "Hi, I'm StudyBot. I can log your sessions, plan your day, manage tasks, courses and flashcards, quiz you, and explain concepts. Try one of these or just type.", items: [], suggestions: ["What should I study today?", "Quiz me", "Explain normalization", "What can you do?"] };

function Rich({ text }) {
  return <>{text.split("\n").map((line, i) => <p key={i}>{line.split(/(\*\*.+?\*\*)/g).map((p, j) => (p.startsWith("**") && p.endsWith("**") ? <b key={j}>{p.slice(2, -2)}</b> : p))}</p>)}</>;
}

export function Bot({ uid, msgs, setMsgs, state, setState, onActions, info }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef(null);
  const input = useRef(null);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [msgs, busy]);
  const send = async (t) => {
    t = t.trim();
    if (!t || busy) return;
    setMsgs((m) => [...m, { role: "me", reply: t }]); setText(""); setBusy(true);
    try {
      const r = await api.chat(uid, t, state);
      setMsgs((m) => [...m, { role: "bot", ...r }]); setState(r.state || null);
      if (r.actions?.length) onActions(r.actions);
    } catch { setMsgs((m) => [...m, { role: "bot", reply: "I couldn't reach the server. Check that the backend is running and try again.", items: [], suggestions: [], error: true }]); }
    finally { setBusy(false); input.current?.focus(); }
  };
  const last = msgs.length - 1;
  return (
    <div className="stack bot-page">
      <div className="page-head"><div><h1 className="page-title">StudyBot</h1><p className="sub">Talks to your real data and follows the same six rules as the app. {info && <>Trained on {info.examples.toLocaleString()} examples across {info.intents} intents.</>}</p></div>
        {state?.mode === "quiz" && <span className="chip lo">Quiz in progress</span>}</div>
      <section className="card chat">
        <div className="chat-log" aria-live="polite">
          {msgs.map((m, i) => (
            <div key={i} className={`msg ${m.role}`}>
              {m.role === "bot" && <span className="bot-av"><Icon name="bot" size={18} /></span>}
              <div className="bubble-wrap">
                <div className={m.error ? "bubble err" : "bubble"}><Rich text={m.reply} /></div>
                {m.items?.length > 0 && <ul className="b-items">{m.items.map((it, k) => <li key={k}><div><strong>{it.title}</strong>{it.sub && <small>{it.sub}</small>}</div>{it.badge && <span className={`chip ${it.tone || ""}`}>{it.badge}</span>}</li>)}</ul>}
                {m.card && <div className="b-card"><small>Flashcard {m.card.n} of {m.card.of}</small><strong>{m.card.front}</strong></div>}
                {i === last && m.suggestions?.length > 0 && <div className="chips">{m.suggestions.map((s) => <button key={s} className="chip click" onClick={() => send(s)}>{s}</button>)}</div>}
              </div>
            </div>))}
          {busy && <div className="msg bot"><span className="bot-av"><Icon name="bot" size={18} /></span><div className="bubble typing" aria-label="StudyBot is typing"><i /><i /><i /></div></div>}
          <div ref={end} />
        </div>
        <form className="chat-form" onSubmit={(e) => { e.preventDefault(); send(text); }}>
          <input ref={input} value={text} onChange={(e) => setText(e.target.value)} placeholder={state?.mode === "quiz" ? "Type your answer…" : "Ask, or say what you studied…"} maxLength={500} aria-label="Message StudyBot" autoFocus />
          <button className="btn primary" disabled={busy || !text.trim()} aria-label="Send"><Icon name="send" size={18} /></button>
        </form>
      </section>
    </div>
  );
}
export { HELLO };

/* ------------------------------------------------------------------ settings */
export function Settings({ user, profile, rules, onSave, onDelete, onSwitch }) {
  const [f, setF] = useState(null);
  const [err, setErr] = useState("");
  const [ok, setOk] = useState(false);
  useEffect(() => { if (profile) setF({ name: profile.name, daily_minutes: profile.daily_minutes, weekly_goal_hours: profile.weekly_goal_hours }); }, [profile]);
  if (!f) return <div className="skeleton tall" />;
  const submit = async (e) => { e.preventDefault(); setErr(""); setOk(false); try { await onSave({ name: f.name.trim(), daily_minutes: Number(f.daily_minutes), weekly_goal_hours: Number(f.weekly_goal_hours) }); setOk(true); } catch (x) { setErr(x.detail || "Couldn't save."); } };
  return (
    <div className="stack">
      <div><h1 className="page-title">Settings</h1><p className="sub">Your profile, and the six rules StudyBuddy enforces everywhere.</p></div>
      <div className="cols">
        <form className="card form" onSubmit={submit}>
          <h3>Profile</h3>
          <label>Name<input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} maxLength={60} /></label>
          <div className="grid2"><label>Study time per day (min)<input type="number" min="30" max="480" value={f.daily_minutes} onChange={(e) => setF({ ...f, daily_minutes: e.target.value })} /></label>
            <label>Weekly goal (hours)<input type="number" min="1" max="80" step="0.5" value={f.weekly_goal_hours} onChange={(e) => setF({ ...f, weekly_goal_hours: e.target.value })} /></label></div>
          <ErrorLine detail={err} />{ok && <p className="ok-line">Saved.</p>}
          <button className="btn primary" disabled={!f.name.trim()}>Save changes</button>
          <hr />
          <div className="row"><button type="button" className="btn ghost" onClick={onSwitch}><Icon name="logout" size={16} />Switch profile</button>
            <button type="button" className="btn danger" onClick={onDelete}><Icon name="trash" size={16} />Delete account</button></div>
          <p className="hint">Deleting removes your courses, topics, sessions, tasks and flashcards permanently.</p>
        </form>
        <section className="card"><h3>The six rules</h3>
          <ol className="rules">{(rules || []).map((r) => <li key={r.id}><b className="rule-badge">{r.id}</b><div><strong>{r.name}</strong><p>{r.summary}</p><small>Applies to: {r.applies}</small></div></li>)}</ol>
        </section>
      </div>
    </div>
  );
}
