import { useEffect, useState } from "react";

export const NAV = [["today", "Today", "home"], ["plan", "Plan", "calendar"], ["courses", "Courses", "book"], ["tasks", "Tasks", "tasks"], ["cards", "Flashcards", "cards"],
  ["focus", "Focus", "timer"], ["progress", "Progress", "chart"], ["bot", "StudyBot", "bot"], ["settings", "Settings", "gear"]];
export const tone = (r) => (r >= 70 ? "hi" : r >= 40 ? "mid" : "lo");
export const fmtDate = (iso, o = { day: "numeric", month: "short" }) => new Date(iso + "T12:00:00").toLocaleDateString("en", o);
export const todayIso = () => new Date().toISOString().slice(0, 10);
export const mins = (n) => (n >= 60 ? `${Math.floor(n / 60)}h${n % 60 ? ` ${n % 60}m` : ""}` : `${n} min`);
export const rel = (d) => (d === 0 ? "today" : d === 1 ? "tomorrow" : d > 1 ? `in ${d} days` : d === -1 ? "yesterday" : `${-d} days ago`);
export const ruleOf = (detail = "") => { const m = detail.match(/^\[(R\d)\]\s*(.*)$/s); return m ? { rule: m[1], text: m[2] } : { rule: null, text: detail }; };

const P = {
  home: "M3 11 12 3l9 8M5 9.5V21h5v-6h4v6h5V9.5", calendar: "M5 5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1ZM4 10h16M8 3v4M16 3v4",
  book: "M5 4h10a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3V4ZM5 17a3 3 0 0 1 3-3h10", tasks: "M9 6h11M9 12h11M9 18h11M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2",
  cards: "M7 7h12a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V8a1 1 0 0 1 1-1ZM4 16V6a1 1 0 0 1 1-1h11", timer: "M12 21a8 8 0 1 0 0-16 8 8 0 0 0 0 16ZM12 9v4l2.5 1.5M9 2h6",
  chart: "M4 20V11M10 20V4M16 20v-6M21 20H3", bot: "M12 3v3M6 8h12a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2ZM9 13h.01M15 13h.01M9.5 17h5",
  gear: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM19.4 13a7.7 7.7 0 0 0 0-2l2-1.5-2-3.4-2.3.9a7.5 7.5 0 0 0-1.7-1L15 3.5h-4L10.6 6a7.5 7.5 0 0 0-1.7 1l-2.3-.9-2 3.4 2 1.5a7.7 7.7 0 0 0 0 2l-2 1.5 2 3.4 2.3-.9c.5.4 1.1.7 1.7 1l.4 2.5h4l.4-2.5c.6-.3 1.2-.6 1.7-1l2.3.9 2-3.4-2-1.5Z",
  plus: "M12 5v14M5 12h14", x: "M6 6l12 12M18 6 6 18", check: "M5 13l4 4L19 7", trash: "M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3", edit: "M4 20h4L19 9l-4-4L4 16v4ZM13.5 6.5l4 4",
  play: "M7 5l12 7-12 7z", pause: "M8 5v14M16 5v14", flame: "M12 3c1 4 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-5 1-9Z", send: "M4 12 20 4l-4 16-4-7-8-1ZM12 13l8-9",
  clock: "M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18ZM12 7v5l3 2", alert: "M12 3 2 20h20zM12 10v4M12 17h.01", flag: "M5 21V4M5 4h13l-2 4 2 4H5", shield: "M12 3 5 6v6c0 4.5 3 7.5 7 9 4-1.5 7-4.5 7-9V6l-7-3Z",
  refresh: "M20 11a8 8 0 0 0-14-4M4 5v4h4M4 13a8 8 0 0 0 14 4M20 19v-4h-4", logout: "M10 4H6a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h4M15 8l4 4-4 4M19 12H9", spark: "M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z",
};
export function Icon({ name, size = 18 }) {
  return <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={P[name]} /></svg>;
}

export function Logo({ light }) {
  return (
    <span className={light ? "logo light" : "logo"}>
      <svg viewBox="0 0 32 32" width="34" height="34" aria-hidden="true">
        <rect x="2" y="2" width="28" height="28" rx="9" fill="#FFD93D" stroke="#1B1B2F" strokeWidth="2.5" />
        <path d="M8 11c3-1.6 6-1.4 8 .8 2-2.2 5-2.4 8-.8v11c-3-1.6-6-1.4-8 .8-2-2.2-5-2.4-8-.8V11Z" fill="#fff" stroke="#1B1B2F" strokeWidth="2" strokeLinejoin="round" />
        <path d="M16 11.8V23" stroke="#1B1B2F" strokeWidth="2" />
      </svg>
      StudyBuddy
    </span>
  );
}

export const Banner = ({ children, onClose, tone: t = "warn" }) => <div className={`banner ${t}`} role="alert"><span>{children}</span>{onClose && <button className="link" onClick={onClose}>Dismiss</button>}</div>;
export const Toast = ({ message }) => (message ? <div className="toast" role="status">{message}</div> : null);

/** Shows an API error, with a badge when it came from one of the six business rules. */
export function ErrorLine({ detail }) {
  if (!detail) return null;
  const { rule, text } = ruleOf(detail);
  return <p className="field-error" role="alert">{rule && <b className="rule-badge">{rule}</b>}{text}</p>;
}

export function Modal({ title, onClose, children, wide }) {
  useEffect(() => { const h = (e) => e.key === "Escape" && onClose(); window.addEventListener("keydown", h); return () => window.removeEventListener("keydown", h); }, [onClose]);
  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={wide ? "dialog wide" : "dialog"} role="dialog" aria-modal="true" aria-label={title}>
        <div className="dialog-head"><h2>{title}</h2><button className="icon-btn" onClick={onClose} aria-label="Close"><Icon name="x" /></button></div>
        {children}
      </div>
    </div>
  );
}

export function Ring({ value, size = 64, stroke = 7, children }) {
  const r = (size - stroke) / 2, C = 2 * Math.PI * r, v = Math.max(0, Math.min(100, value));
  return (
    <div className={`ring ${tone(v)}`} style={{ width: size, height: size }} role="img" aria-label={`${Math.round(v)} percent`}>
      <svg viewBox={`0 0 ${size} ${size}`}><circle cx={size / 2} cy={size / 2} r={r} className="ring-bg" strokeWidth={stroke} /><circle cx={size / 2} cy={size / 2} r={r} className="ring-fg" strokeWidth={stroke} strokeDasharray={`${(v / 100) * C} ${C}`} transform={`rotate(-90 ${size / 2} ${size / 2})`} /></svg>
      <strong style={{ fontSize: size * 0.28 }}>{children ?? <>{Math.round(v)}<small>%</small></>}</strong>
    </div>
  );
}

export const Stars = ({ value, onChange, label }) => (
  <div className="stars" role="group" aria-label={label}>{[1, 2, 3, 4, 5].map((n) => <button key={n} type="button" className={n <= value ? "on" : ""} aria-label={`${n} out of 5`} aria-pressed={n === value} onClick={() => onChange(n)}>★</button>)}</div>
);

export const Swatches = ({ value, onChange, colors }) => (
  <div className="swatches" role="radiogroup" aria-label="Colour">{colors.map((c) => <button type="button" key={c} role="radio" aria-checked={value === c} aria-label={c} className={value === c ? "on" : ""} style={{ background: c }} onClick={() => onChange(c)} />)}</div>
);
export const COLORS = ["#FFD93D", "#B79CFF", "#5ED3A0", "#FF8A7A", "#6CB8FF", "#F9A8D4", "#FDBA74", "#A3E635"];

/* ---------------------------------------------------------------- artwork */
export function DeskArt() {
  return (
    <svg className="desk-art" viewBox="0 0 520 420" role="img" aria-label="Illustration of a desk with books, a notebook, a lamp and a plant">
      <rect x="40" y="330" width="440" height="22" rx="8" fill="#1B1B2F" />
      <rect x="70" y="352" width="14" height="50" fill="#1B1B2F" /><rect x="436" y="352" width="14" height="50" fill="#1B1B2F" />
      <circle cx="262" cy="170" r="150" fill="#FFD93D" opacity=".28" />
      <g stroke="#1B1B2F" strokeWidth="4" strokeLinejoin="round">
        <rect x="70" y="262" width="150" height="34" rx="6" fill="#FF7A66" /><rect x="84" y="228" width="130" height="34" rx="6" fill="#6CB8FF" /><rect x="64" y="296" width="160" height="34" rx="6" fill="#B79CFF" />
        <path d="M70 262h150" /><path d="M110 270v18M130 270v18" strokeWidth="3" />
        <path d="M250 328 262 190l120 0 22 138Z" fill="#fff" /><path d="M262 190c40-18 80-18 120 0" fill="none" /><path d="M322 196v130" />
        <path d="M274 224h36M274 246h30M274 268h36M334 224h36M334 246h30" strokeWidth="3" strokeLinecap="round" fill="none" />
        <path d="M410 330V210l40-40" fill="none" strokeWidth="5" strokeLinecap="round" /><path d="M430 156l40 22-14 22-44-18Z" fill="#FFD93D" />
        <rect x="392" y="318" width="40" height="12" rx="4" fill="#1B1B2F" />
        <path d="M128 228c-6-38 4-66 26-84 4 36-6 66-26 84Zm0 0c-16-26-44-36-70-30 8 30 36 40 70 30Z" fill="#5ED3A0" />
      </g>
      <g stroke="#1B1B2F" strokeWidth="3" strokeLinecap="round" fill="none"><path d="M432 200l-6 40M452 206l8 34M444 196l2 44" opacity=".35" /></g>
      <g className="spark"><path d="M80 90l6 14 14 6-14 6-6 14-6-14-14-6 14-6z" fill="#1B1B2F" /><path d="M470 80l4 9 9 4-9 4-4 9-4-9-9-4 9-4z" fill="#FF7A66" /></g>
    </svg>
  );
}

const EMPTY = {
  tasks: <><rect x="34" y="26" width="92" height="110" rx="12" fill="#fff" stroke="#1B1B2F" strokeWidth="4" /><path d="M50 60h14M50 82h14M50 104h14" stroke="#1B1B2F" strokeWidth="4" strokeLinecap="round" /><path d="M74 60h38M74 82h30M74 104h38" stroke="#D9D4E8" strokeWidth="6" strokeLinecap="round" /><circle cx="120" cy="122" r="22" fill="#5ED3A0" stroke="#1B1B2F" strokeWidth="4" /><path d="M110 122l7 7 13-14" stroke="#1B1B2F" strokeWidth="4.5" fill="none" strokeLinecap="round" strokeLinejoin="round" /></>,
  cards: <><rect x="44" y="40" width="86" height="60" rx="10" fill="#B79CFF" stroke="#1B1B2F" strokeWidth="4" transform="rotate(-8 87 70)" /><rect x="36" y="62" width="86" height="60" rx="10" fill="#FFD93D" stroke="#1B1B2F" strokeWidth="4" transform="rotate(4 79 92)" /><text x="79" y="105" textAnchor="middle" fontSize="38" fontWeight="800" fill="#1B1B2F" fontFamily="Georgia,serif">?</text></>,
  courses: <><rect x="34" y="70" width="100" height="22" rx="5" fill="#FF7A66" stroke="#1B1B2F" strokeWidth="4" /><rect x="44" y="46" width="86" height="24" rx="5" fill="#6CB8FF" stroke="#1B1B2F" strokeWidth="4" /><rect x="30" y="92" width="108" height="22" rx="5" fill="#B79CFF" stroke="#1B1B2F" strokeWidth="4" /><circle cx="128" cy="40" r="14" fill="#FFD93D" stroke="#1B1B2F" strokeWidth="4" /></>,
  sessions: <><circle cx="80" cy="80" r="46" fill="#fff" stroke="#1B1B2F" strokeWidth="4" /><path d="M80 52v30l20 12" stroke="#1B1B2F" strokeWidth="5" strokeLinecap="round" fill="none" /><circle cx="124" cy="36" r="12" fill="#FFD93D" stroke="#1B1B2F" strokeWidth="4" /></>,
};
export const Empty = ({ kind = "tasks", title, children, action }) => (
  <div className="empty"><svg viewBox="0 0 160 150" width="130" height="122" aria-hidden="true">{EMPTY[kind]}</svg><h3>{title}</h3><p>{children}</p>{action}</div>
);

export function Heatmap({ days }) {
  const max = Math.max(60, ...days.map((d) => d.minutes));
  const lvl = (m) => (m === 0 ? 0 : m < 0.25 * max ? 1 : m < 0.5 * max ? 2 : m < 0.75 * max ? 3 : 4);
  const first = new Date(days[0].date + "T12:00:00").getDay();   // pad so columns are Sunday-first weeks
  const cells = [...Array(first).fill(null), ...days];
  return (
    <div className="heat" role="img" aria-label="Study activity over the last 12 weeks">
      {cells.map((d, i) => d ? <i key={d.date} className={`h${lvl(d.minutes)}`} title={`${fmtDate(d.date)}: ${mins(d.minutes)}`} /> : <i key={`p${i}`} className="hp" />)}
    </div>
  );
}

export function useLocal(key, init) {
  const [v, setV] = useState(() => { try { return JSON.parse(localStorage.getItem(key)) ?? init; } catch { return init; } });
  useEffect(() => { try { localStorage.setItem(key, JSON.stringify(v)); } catch { /* ignore */ } }, [key, v]);
  return [v, setV];
}
