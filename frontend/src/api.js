const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function req(path, options) {
  const res = await fetch(BASE + path, { headers: { "Content-Type": "application/json" }, ...options });
  if (!res.ok) {
    const text = await res.text();
    const err = new Error(text);
    err.status = res.status;
    try {
      const d = JSON.parse(text).detail;
      err.detail = typeof d === "string" ? d : Array.isArray(d) ? d.map((x) => x.msg.replace(/^Value error, /, "")).join(" ") : "";
    } catch { err.detail = ""; }
    throw err;
  }
  return res.json();
}
const send = (method, path, body) => req(path, { method, body: JSON.stringify(body) });
const del = (path, uid) => req(`${path}?user_id=${uid}`, { method: "DELETE" });

export const api = {
  // profile
  createProfile: (p) => send("POST", "/profiles", p),
  profile: (id) => req(`/profiles/${id}`),
  updateProfile: (id, p) => send("PATCH", `/profiles/${id}`, p),
  deleteProfile: (id) => req(`/profiles/${id}`, { method: "DELETE" }),
  demo: (id) => send("POST", `/demo/${id}`, {}),
  rules: () => req("/rules"),
  // reads
  dashboard: (id) => req(`/dashboard/${id}`),
  plan: (id) => req(`/plan/${id}?days=7`),
  analytics: (id) => req(`/analytics/${id}`),
  // courses + topics
  courses: (id) => req(`/courses/${id}`),
  addCourse: (c) => send("POST", "/courses", c),
  editCourse: (id, p) => send("PATCH", `/courses/${id}`, p),
  removeCourse: (id, uid) => del(`/courses/${id}`, uid),
  topics: (id) => req(`/topics/${id}`),
  addTopic: (t) => send("POST", "/topics", t),
  editTopic: (id, p) => send("PATCH", `/topics/${id}`, p),
  removeTopic: (id, uid) => del(`/topics/${id}`, uid),
  // sessions
  sessions: (id) => req(`/sessions/${id}?days=120&limit=200`),
  log: (s) => send("POST", "/sessions", s),
  editSession: (id, p) => send("PATCH", `/sessions/${id}`, p),
  removeSession: (id, uid) => del(`/sessions/${id}`, uid),
  // tasks
  tasks: (id) => req(`/tasks/${id}`),
  addTask: (t) => send("POST", "/tasks", t),
  editTask: (id, p) => send("PATCH", `/tasks/${id}`, p),
  removeTask: (id, uid) => del(`/tasks/${id}`, uid),
  // flashcards
  decks: (id) => req(`/decks/${id}`),
  addDeck: (d) => send("POST", "/decks", d),
  editDeck: (id, p) => send("PATCH", `/decks/${id}`, p),
  removeDeck: (id, uid) => del(`/decks/${id}`, uid),
  cards: (id, deck) => req(`/cards/${id}${deck ? `?deck_id=${deck}` : ""}`),
  addCard: (c) => send("POST", "/cards", c),
  editCard: (id, p) => send("PATCH", `/cards/${id}`, p),
  removeCard: (id, uid) => del(`/cards/${id}`, uid),
  study: (id, deck) => req(`/study/${id}${deck ? `?deck_id=${deck}` : ""}`),
  review: (id, user_id, grade) => send("POST", `/cards/${id}/review`, { user_id, grade }),
  // StudyBot
  chat: (user_id, message, state) => send("POST", "/chat", { user_id, message, state }),
  chatInfo: () => req("/chat/info"),
};
export const OFFLINE = "Can't reach the StudyBuddy server. Start it with: python -m uvicorn app.main:app --reload";
