import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { CardDialog, DeckDialog } from "./dialogs";
import { Empty, fmtDate, Icon, Modal, mins, rel, ErrorLine } from "./ui";

/* ------------------------------------------------------------------ tasks */
export function Tasks({ tasks, onAdd, onEdit, onDelete, onToggle }) {
  if (!tasks) return <div className="skeleton tall" />;
  const open = tasks.filter((t) => !t.done), done = tasks.filter((t) => t.done);
  const groups = [["Overdue", open.filter((t) => t.overdue), "lo"], ["Next 7 days", open.filter((t) => !t.overdue && t.days_left <= 7), "mid"], ["Later", open.filter((t) => t.days_left > 7), "hi"]];
  const Row = ({ t }) => (
    <li className={t.done ? "done" : ""}>
      <button className={t.done ? "check on" : "check"} onClick={() => onToggle(t)} aria-label={t.done ? `Reopen ${t.title}` : `Mark ${t.title} done`}>{t.done && <Icon name="check" size={14} />}</button>
      <div className="grow"><strong>{t.title}</strong><small>{t.course || "General"} · {mins(t.est_minutes)} · due {fmtDate(t.due_date)}</small></div>
      <span className={`pri p${t.priority}`}>{["", "High", "Normal", "Low"][t.priority]}</span>
      {!t.done && <span className={`chip ${t.overdue || t.days_left <= 1 ? "lo" : t.days_left <= 3 ? "mid" : "hi"}`}>{t.overdue ? "overdue" : rel(t.days_left)}</span>}
      <button className="icon-btn" onClick={() => onEdit(t)} aria-label={`Edit ${t.title}`}><Icon name="edit" size={16} /></button>
      <button className="icon-btn" onClick={() => onDelete(t)} aria-label={`Delete ${t.title}`}><Icon name="trash" size={16} /></button>
    </li>
  );
  return (
    <div className="stack">
      <div className="page-head"><div><h1 className="page-title">Tasks and deadlines</h1><p className="sub">Assignments, readings and anything with a due date. Rule R6 keeps it realistic: no more than three open tasks on one day.</p></div>
        <button className="btn primary" onClick={onAdd}><Icon name="plus" size={16} />Add task</button></div>
      {tasks.length === 0 && <section className="card"><Empty kind="tasks" title="No tasks yet" action={<button className="btn primary" onClick={onAdd}>Add a task</button>}>Add deadlines here, or tell StudyBot: "add a task submit report by Friday".</Empty></section>}
      {groups.map(([title, rows, t]) => rows.length > 0 && (
        <section key={title} className="card"><div className="card-head"><h3>{title}</h3><span className={`chip ${t}`}>{rows.length}</span></div><ul className="list">{rows.map((x) => <Row key={x.id} t={x} />)}</ul></section>
      ))}
      {done.length > 0 && <section className="card"><div className="card-head"><h3>Completed</h3><span className="chip">{done.length}</span></div><ul className="list">{done.map((x) => <Row key={x.id} t={x} />)}</ul></section>}
    </div>
  );
}

/* ------------------------------------------------------------------ flashcards */
const GRADE = [["Again", 0, "lo"], ["Hard", 1, "mid"], ["Good", 2, "hi"], ["Easy", 3, "easy"]];
const days = (n) => (n === 0 ? "today" : n === 1 ? "1 day" : `${n} days`);

function StudyMode({ uid, deck, onClose, onDone }) {
  const [queue, setQueue] = useState(null);
  const [i, setI] = useState(0);
  const [flip, setFlip] = useState(false);
  const [tally, setTally] = useState([0, 0, 0, 0]);
  const [err, setErr] = useState("");
  useEffect(() => { api.study(uid, deck?.id).then(setQueue).catch((e) => setErr(e.detail || "Couldn't load cards")); }, [uid, deck]);
  const card = queue?.[i];
  const grade = useCallback(async (g) => {
    if (!card) return;
    try { await api.review(card.id, uid, g); setTally((t) => t.map((n, k) => (k === g ? n + 1 : n))); setFlip(false); setI((n) => n + 1); } catch (e) { setErr(e.detail || "Couldn't save that review"); }
  }, [card, uid]);
  useEffect(() => {
    const h = (e) => {
      if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA") return;
      if (e.key === " ") { e.preventDefault(); setFlip(true); }
      if (flip && ["1", "2", "3", "4"].includes(e.key)) grade(Number(e.key) - 1);
    };
    window.addEventListener("keydown", h); return () => window.removeEventListener("keydown", h);
  }, [flip, grade]);
  const finished = queue && i >= queue.length;
  useEffect(() => { if (finished) onDone(); }, [finished]);  // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Modal title={deck ? `Study: ${deck.name}` : "Study due cards"} onClose={onClose} wide>
      {!queue ? <div className="skeleton" style={{ height: 220 }} /> : queue.length === 0 ? (
        <Empty kind="cards" title="Nothing due">You're all caught up. Come back tomorrow or add more cards.</Empty>
      ) : finished ? (
        <div className="summary"><h3>Session complete</h3><p className="sub">{queue.length} cards reviewed. Cards you marked Again return today; the rest are scheduled further out.</p>
          <div className="tally">{GRADE.map(([l, g, t]) => <div key={l} className={`chip ${t}`}>{l}<b>{tally[g]}</b></div>)}</div><button className="btn primary" onClick={onClose}>Done</button></div>
      ) : (
        <div className="study">
          <div className="study-top"><span className="muted">Card {i + 1} of {queue.length}</span><span className="chip" style={{ background: card.color }}>{card.deck}</span></div>
          <div className="meter big"><i className="hi" style={{ width: `${(100 * i) / queue.length}%` }} /></div>
          <button className={flip ? "flash flipped" : "flash"} onClick={() => setFlip(true)} aria-label="Show answer">
            <small>{flip ? "Answer" : "Question"}</small><p>{flip ? card.back : card.front}</p>{!flip && <span className="muted">Click or press space to reveal</span>}
          </button>
          {flip && <div className="grades">{GRADE.map(([l, g, t]) => <button key={l} className={`grade ${t}`} onClick={() => grade(g)}><b>{l}</b><small>{days(card.next[g])}</small><kbd>{g + 1}</kbd></button>)}</div>}
          <ErrorLine detail={err} />
        </div>
      )}
    </Modal>
  );
}

export function Flashcards({ uid, decks, courses, reload, toast, fail }) {
  const [openId, setOpenId] = useState(null);
  const [cards, setCards] = useState([]);
  const [dlg, setDlg] = useState(null);
  const [studying, setStudying] = useState(null);
  const deck = decks?.find((d) => d.id === openId);
  const loadCards = useCallback(() => { if (openId) api.cards(uid, openId).then(setCards).catch(fail); }, [uid, openId, fail]);
  useEffect(loadCards, [loadCards]);
  if (!decks) return <div className="skeleton tall" />;
  const totalDue = decks.reduce((n, d) => n + d.due, 0);
  const saveDeck = (d) => async (p) => { d ? await api.editDeck(d.id, { user_id: uid, ...p }) : await api.addDeck({ user_id: uid, ...p }); toast(d ? "Deck updated" : "Deck created"); reload(); };
  const saveCard = (c) => async (p) => { c ? await api.editCard(c.id, { user_id: uid, ...p }) : await api.addCard({ user_id: uid, ...p }); toast(c ? "Card updated" : "Card added"); reload(); loadCards(); };
  const delDeck = async (d) => { if (!window.confirm(`Delete the deck "${d.name}" and its ${d.cards} cards?`)) return; try { await api.removeDeck(d.id, uid); toast("Deck deleted"); setOpenId(null); reload(); } catch (e) { fail(e); } };
  const delCard = async (c) => { try { await api.removeCard(c.id, uid); toast("Card deleted"); reload(); loadCards(); } catch (e) { fail(e); } };
  return (
    <div className="stack">
      {!deck ? (
        <>
          <div className="page-head"><div><h1 className="page-title">Flashcards</h1><p className="sub">Spaced repetition (SM-2): cards you know come back later and later, cards you miss come back today.</p></div>
            <div className="row"><button className="btn ghost" onClick={() => setStudying({})} disabled={!totalDue}><Icon name="play" size={16} />Study {totalDue} due</button><button className="btn primary" onClick={() => setDlg({ type: "deck" })}><Icon name="plus" size={16} />New deck</button></div></div>
          {decks.length === 0 && <section className="card"><Empty kind="cards" title="No decks yet" action={<button className="btn primary" onClick={() => setDlg({ type: "deck" })}>Create a deck</button>}>Make a deck, add cards, or tell StudyBot: "flashcard: question = answer".</Empty></section>}
          <div className="deck-grid">{decks.map((d) => (
            <article key={d.id} className="deck" style={{ "--c": d.color }}>
              <button className="deck-main" onClick={() => setOpenId(d.id)}><h3>{d.name}</h3><p>{d.cards} card{d.cards !== 1 ? "s" : ""}</p>
                <div className="deck-stats"><span className={d.due ? "chip lo" : "chip hi"}>{d.due} due</span><span className="chip">{d.new} new</span><span className="chip">{d.mature} mature</span></div></button>
              <div className="deck-act"><button className="btn mini" onClick={() => setStudying(d)} disabled={!d.due}>Study</button>
                <button className="icon-btn" onClick={() => setDlg({ type: "deck", deck: d })} aria-label={`Edit ${d.name}`}><Icon name="edit" size={16} /></button>
                <button className="icon-btn" onClick={() => delDeck(d)} aria-label={`Delete ${d.name}`}><Icon name="trash" size={16} /></button></div>
            </article>))}</div>
        </>
      ) : (
        <>
          <div className="page-head"><div><button className="link back" onClick={() => setOpenId(null)}>← All decks</button><h1 className="page-title">{deck.name}</h1><p className="sub">{deck.cards} cards · {deck.due} due · {deck.new} new</p></div>
            <div className="row"><button className="btn ghost" onClick={() => setStudying(deck)} disabled={!deck.due}><Icon name="play" size={16} />Study</button><button className="btn primary" onClick={() => setDlg({ type: "card" })}><Icon name="plus" size={16} />Add card</button></div></div>
          <section className="card">{cards.length === 0 ? <Empty kind="cards" title="This deck is empty">Add your first card.</Empty> : (
            <ul className="list cards-list">{cards.map((c) => (
              <li key={c.id}><div className="grow"><strong>{c.front}</strong><small>{c.back}</small></div>
                <span className={`chip ${c.due_date <= new Date().toISOString().slice(0, 10) ? "lo" : "hi"}`}>{c.reps === 0 ? "new" : c.due_date <= new Date().toISOString().slice(0, 10) ? "due" : `in ${c.interval}d`}</span>
                <button className="icon-btn" onClick={() => setDlg({ type: "card", card: c })} aria-label={`Edit card ${c.front}`}><Icon name="edit" size={16} /></button>
                <button className="icon-btn" onClick={() => delCard(c)} aria-label={`Delete card ${c.front}`}><Icon name="trash" size={16} /></button></li>))}</ul>)}</section>
        </>
      )}
      {dlg?.type === "deck" && <DeckDialog deck={dlg.deck} onSave={saveDeck(dlg.deck)} onClose={() => setDlg(null)} />}
      {dlg?.type === "card" && <CardDialog card={dlg.card} decks={decks} deckId={openId} onSave={saveCard(dlg.card)} onClose={() => setDlg(null)} />}
      {studying && <StudyMode uid={uid} deck={studying.id ? studying : null} onClose={() => setStudying(null)} onDone={() => { reload(); loadCards(); }} />}
    </div>
  );
}

/* ------------------------------------------------------------------ focus timer */
const MODES = { focus: ["Focus", 25, "#FFD93D"], short: ["Short break", 5, "#5ED3A0"], long: ["Long break", 15, "#6CB8FF"] };

export function Focus({ topics, onLog, toast }) {
  const [mode, setMode] = useState("focus");
  const [len, setLen] = useState({ focus: 25, short: 5, long: 15 });
  const [topic, setTopic] = useState(topics?.[0]?.id ?? "");
  const [left, setLeft] = useState(len.focus * 60);
  const [running, setRunning] = useState(false);
  const [rounds, setRounds] = useState(0);
  const [err, setErr] = useState("");
  const endAt = useRef(0);
  const total = len[mode] * 60;
  useEffect(() => { if (!topic && topics?.length) setTopic(topics[0].id); }, [topics, topic]);
  useEffect(() => { if (!running) setLeft(len[mode] * 60); }, [mode, len, running]);
  const finish = useCallback(async () => {
    setRunning(false);
    if (mode === "focus") {
      try { const r = await onLog({ topic_id: Number(topic), minutes: len.focus, kind: "study", note: "Focus timer" }); toast(`Logged ${len.focus} min on ${r.topic}. Readiness ${r.readiness_before}% to ${r.readiness_after}%`); setErr(""); }
      catch (e) { setErr(e.detail || "Couldn't log the session."); }
      const n = rounds + 1; setRounds(n); setMode(n % 4 === 0 ? "long" : "short");
    } else setMode("focus");
  }, [mode, topic, len, onLog, toast, rounds]);
  useEffect(() => {
    if (!running) return;
    const t = setInterval(() => { const s = Math.max(0, Math.round((endAt.current - Date.now()) / 1000)); setLeft(s); if (s <= 0) finish(); }, 250);
    return () => clearInterval(t);
  }, [running, finish]);
  useEffect(() => { document.title = running ? `${String(Math.floor(left / 60)).padStart(2, "0")}:${String(left % 60).padStart(2, "0")} · StudyBuddy` : "StudyBuddy"; return () => { document.title = "StudyBuddy"; }; }, [running, left]);
  const start = () => { endAt.current = Date.now() + left * 1000; setRunning(true); };
  const elapsed = Math.floor((total - left) / 60);
  const logEarly = async () => {
    setRunning(false);
    try { const r = await onLog({ topic_id: Number(topic), minutes: elapsed, kind: "study", note: "Focus timer (ended early)" }); toast(`Logged ${elapsed} min on ${r.topic}`); setErr(""); setLeft(total); } catch (e) { setErr(e.detail || "Couldn't log the session."); }
  };
  const R = 110, C = 2 * Math.PI * R, frac = total ? left / total : 1;
  const mm = String(Math.floor(left / 60)).padStart(2, "0"), ss = String(left % 60).padStart(2, "0");
  if (!topics) return <div className="skeleton tall" />;
  if (!topics.length) return <div className="stack"><h1 className="page-title">Focus timer</h1><section className="card"><Empty kind="sessions" title="Add a topic first">The timer logs your study time to a topic.</Empty></section></div>;
  return (
    <div className="stack">
      <div><h1 className="page-title">Focus timer</h1><p className="sub">Pomodoro blocks. A finished focus block is logged to your topic automatically, subject to the daily cap (R2).</p></div>
      <section className="card focus">
        <div className="seg" role="group" aria-label="Timer mode">{Object.entries(MODES).map(([k, [l]]) => <button key={k} className={mode === k ? "on" : ""} aria-pressed={mode === k} disabled={running} onClick={() => setMode(k)}>{l}</button>)}</div>
        <div className="dial">
          <svg viewBox="0 0 260 260"><circle cx="130" cy="130" r={R} className="dial-bg" /><circle cx="130" cy="130" r={R} className="dial-fg" style={{ stroke: MODES[mode][2] }} strokeDasharray={`${frac * C} ${C}`} transform="rotate(-90 130 130)" /></svg>
          <div className="dial-t"><strong aria-live="off">{mm}:{ss}</strong><small>{MODES[mode][0]} · round {rounds + 1}</small></div>
        </div>
        <div className="row center">
          {!running ? <button className="btn primary big" onClick={start}><Icon name="play" size={18} />{left < total ? "Resume" : "Start"}</button> : <button className="btn ghost big" onClick={() => setRunning(false)}><Icon name="pause" size={18} />Pause</button>}
          <button className="btn ghost" onClick={() => { setRunning(false); setLeft(total); }}><Icon name="refresh" size={16} />Reset</button>
          {mode === "focus" && elapsed >= 5 && <button className="btn ghost" onClick={logEarly}>Log {elapsed} min now</button>}
        </div>
        <div className="grid2 focus-opts">
          <label>Studying<select value={topic} onChange={(e) => setTopic(e.target.value)}>{topics.map((t) => <option key={t.id} value={t.id}>{t.course}: {t.name}</option>)}</select></label>
          <label>{MODES[mode][0]} length (min)<input type="number" min={mode === "focus" ? 5 : 1} max="90" value={len[mode]} disabled={running} onChange={(e) => setLen({ ...len, [mode]: Math.max(mode === "focus" ? 5 : 1, Math.min(90, Number(e.target.value) || 1)) })} /></label>
        </div>
        <ErrorLine detail={err} />
      </section>
    </div>
  );
}
