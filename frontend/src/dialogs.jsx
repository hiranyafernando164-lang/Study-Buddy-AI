import { useState } from "react";
import { COLORS, ErrorLine, Modal, Stars, Swatches, todayIso } from "./ui";

/** Wraps a form: runs onSave, shows rule/validation errors inline, closes on success. */
function useSubmit(onSave, onClose) {
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = (build) => async (e) => {
    e.preventDefault(); setBusy(true); setErr("");
    try { await onSave(build()); onClose(); } catch (x) { setErr(x.detail || "Something went wrong. Please try again."); setBusy(false); }
  };
  return { err, busy, submit };
}

export function SessionDialog({ topics, session, preset = {}, onSave, onClose }) {
  const [f, setF] = useState({ topic_id: session?.topic_id ?? preset.topic_id ?? topics[0]?.id, kind: session?.kind ?? preset.kind ?? "study", minutes: session?.minutes ?? preset.minutes ?? 30, score: session?.score ?? "", date: session?.date ?? todayIso(), note: session?.note ?? "" });
  const { err, busy, submit } = useSubmit(onSave, onClose);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const editing = !!session;
  return (
    <Modal title={editing ? "Edit session" : "Log a session"} onClose={onClose}>
      <form className="form" onSubmit={submit(() => ({ topic_id: Number(f.topic_id), kind: f.kind, minutes: Number(f.minutes), score: f.kind === "quiz" ? Number(f.score) : null, date: f.date, note: f.note || null }))}>
        <label>Topic<select value={f.topic_id} onChange={set("topic_id")}>{topics.map((t) => <option key={t.id} value={t.id}>{t.course}: {t.name}</option>)}</select></label>
        <div className="seg" role="group" aria-label="Type">{[["study", "Study"], ["quiz", "Quiz"]].map(([v, l]) => <button type="button" key={v} className={f.kind === v ? "on" : ""} aria-pressed={f.kind === v} onClick={() => setF({ ...f, kind: v })}>{l}</button>)}</div>
        <div className="grid2">
          <label>Minutes<input type="number" min="5" max="480" value={f.minutes} onChange={set("minutes")} /></label>
          {f.kind === "quiz" ? <label>Score (0-100)<input type="number" min="0" max="100" value={f.score} onChange={set("score")} required /></label> : <label>Date<input type="date" max={todayIso()} value={f.date} onChange={set("date")} /></label>}
        </div>
        {f.kind === "quiz" && <label>Date<input type="date" max={todayIso()} value={f.date} onChange={set("date")} /></label>}
        <label>Note (optional)<input value={f.note} onChange={set("note")} maxLength={200} placeholder="What did you cover?" /></label>
        <ErrorLine detail={err} />
        <button className="btn primary" disabled={busy || !(Number(f.minutes) >= 5)}>{editing ? "Save changes" : "Log session"}</button>
      </form>
    </Modal>
  );
}

export function CourseDialog({ course, onSave, onClose }) {
  const [f, setF] = useState({ name: course?.name ?? "", exam_date: course?.exam_date ?? "", color: course?.color ?? COLORS[0] });
  const { err, busy, submit } = useSubmit(onSave, onClose);
  return (
    <Modal title={course ? "Edit course" : "Add a course"} onClose={onClose}>
      <form className="form" onSubmit={submit(() => ({ name: f.name.trim(), exam_date: f.exam_date || null, clear_exam: !!course && !f.exam_date, color: f.color }))}>
        <label>Course name<input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="e.g. Organic Chemistry" autoFocus maxLength={60} /></label>
        <label>Exam date (optional)<input type="date" value={f.exam_date} min={course ? undefined : todayIso()} onChange={(e) => setF({ ...f, exam_date: e.target.value })} /></label>
        <div><span className="lbl">Colour</span><Swatches value={f.color} onChange={(color) => setF({ ...f, color })} colors={COLORS} /></div>
        <ErrorLine detail={err} />
        <button className="btn primary" disabled={busy || !f.name.trim()}>{course ? "Save changes" : "Add course"}</button>
      </form>
    </Modal>
  );
}

export function TopicDialog({ topic, courses, courseId, onSave, onClose }) {
  const [f, setF] = useState({ name: topic?.name ?? "", weight: topic?.weight ?? 3, confidence: topic?.confidence ?? 3, course_id: topic?.course_id ?? courseId ?? courses[0]?.id });
  const { err, busy, submit } = useSubmit(onSave, onClose);
  return (
    <Modal title={topic ? "Edit topic" : "Add a topic"} onClose={onClose}>
      <form className="form" onSubmit={submit(() => ({ name: f.name.trim(), weight: f.weight, confidence: f.confidence, course_id: Number(f.course_id) }))}>
        <label>Topic name<input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="e.g. Thermodynamics" autoFocus maxLength={80} /></label>
        <label>Course<select value={f.course_id} onChange={(e) => setF({ ...f, course_id: e.target.value })}>{courses.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        <div className="grid2"><div><span className="lbl">Importance in the exam</span><Stars value={f.weight} onChange={(weight) => setF({ ...f, weight })} label="Importance" /></div>
          <div><span className="lbl">Your confidence</span><Stars value={f.confidence} onChange={(confidence) => setF({ ...f, confidence })} label="Confidence" /></div></div>
        <ErrorLine detail={err} />
        <button className="btn primary" disabled={busy || !f.name.trim()}>{topic ? "Save changes" : "Add topic"}</button>
      </form>
    </Modal>
  );
}

export function TaskDialog({ task, courses, onSave, onClose }) {
  const [f, setF] = useState({ title: task?.title ?? "", due_date: task?.due_date ?? todayIso(), priority: task?.priority ?? 2, est_minutes: task?.est_minutes ?? 60, course_id: task?.course_id ?? "" });
  const { err, busy, submit } = useSubmit(onSave, onClose);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  return (
    <Modal title={task ? "Edit task" : "Add a task"} onClose={onClose}>
      <form className="form" onSubmit={submit(() => ({ title: f.title.trim(), due_date: f.due_date, priority: Number(f.priority), est_minutes: Number(f.est_minutes), course_id: f.course_id ? Number(f.course_id) : null, clear_course: !!task && !f.course_id }))}>
        <label>Title<input value={f.title} onChange={set("title")} placeholder="e.g. Submit lab report" autoFocus maxLength={120} /></label>
        <div className="grid2"><label>Due date<input type="date" value={f.due_date} min={task ? undefined : todayIso()} onChange={set("due_date")} /></label>
          <label>Estimated time (min)<input type="number" min="5" max="1440" value={f.est_minutes} onChange={set("est_minutes")} /></label></div>
        <div className="grid2"><label>Priority<select value={f.priority} onChange={set("priority")}><option value={1}>High</option><option value={2}>Normal</option><option value={3}>Low</option></select></label>
          <label>Course<select value={f.course_id} onChange={set("course_id")}><option value="">No course</option>{courses.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label></div>
        <ErrorLine detail={err} />
        <button className="btn primary" disabled={busy || !f.title.trim()}>{task ? "Save changes" : "Add task"}</button>
      </form>
    </Modal>
  );
}

export function DeckDialog({ deck, onSave, onClose }) {
  const [f, setF] = useState({ name: deck?.name ?? "", color: deck?.color ?? COLORS[0] });
  const { err, busy, submit } = useSubmit(onSave, onClose);
  return (
    <Modal title={deck ? "Edit deck" : "New deck"} onClose={onClose}>
      <form className="form" onSubmit={submit(() => ({ name: f.name.trim(), color: f.color }))}>
        <label>Deck name<input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="e.g. Organic mechanisms" autoFocus maxLength={60} /></label>
        <div><span className="lbl">Colour</span><Swatches value={f.color} onChange={(color) => setF({ ...f, color })} colors={COLORS} /></div>
        <ErrorLine detail={err} />
        <button className="btn primary" disabled={busy || !f.name.trim()}>{deck ? "Save changes" : "Create deck"}</button>
      </form>
    </Modal>
  );
}

export function CardDialog({ card, decks, deckId, onSave, onClose }) {
  const [f, setF] = useState({ front: card?.front ?? "", back: card?.back ?? "", deck_id: card?.deck_id ?? deckId ?? decks[0]?.id });
  const { err, busy, submit } = useSubmit(onSave, onClose);
  return (
    <Modal title={card ? "Edit flashcard" : "New flashcard"} onClose={onClose}>
      <form className="form" onSubmit={submit(() => ({ front: f.front.trim(), back: f.back.trim(), deck_id: Number(f.deck_id) }))}>
        <label>Deck<select value={f.deck_id} onChange={(e) => setF({ ...f, deck_id: e.target.value })}>{decks.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
        <label>Question<textarea rows={2} value={f.front} onChange={(e) => setF({ ...f, front: e.target.value })} placeholder="What does ACID stand for?" autoFocus maxLength={300} /></label>
        <label>Answer<textarea rows={3} value={f.back} onChange={(e) => setF({ ...f, back: e.target.value })} placeholder="Atomicity, Consistency, Isolation, Durability" maxLength={600} /></label>
        <ErrorLine detail={err} />
        <button className="btn primary" disabled={busy || !f.front.trim() || !f.back.trim()}>{card ? "Save changes" : "Add card"}</button>
      </form>
    </Modal>
  );
}
