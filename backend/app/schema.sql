CREATE TABLE IF NOT EXISTS profiles (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, daily_minutes INTEGER NOT NULL DEFAULT 90 CHECK (daily_minutes BETWEEN 30 AND 480),
  weekly_goal_hours REAL NOT NULL DEFAULT 10 CHECK (weekly_goal_hours > 0), created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS courses (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES profiles(id), name TEXT NOT NULL, color TEXT NOT NULL DEFAULT '#F97316',
  exam_date TEXT, created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS topics (
  id INTEGER PRIMARY KEY, course_id INTEGER NOT NULL REFERENCES courses(id), user_id INTEGER NOT NULL REFERENCES profiles(id), name TEXT NOT NULL,
  weight INTEGER NOT NULL DEFAULT 3 CHECK (weight BETWEEN 1 AND 5), confidence INTEGER NOT NULL DEFAULT 3 CHECK (confidence BETWEEN 1 AND 5),
  created_at TEXT NOT NULL DEFAULT (date('now'))
);
-- kind 'quiz' sessions carry a score from 0 to 100.
CREATE TABLE IF NOT EXISTS sessions (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES profiles(id), topic_id INTEGER NOT NULL REFERENCES topics(id),
  date TEXT NOT NULL, minutes INTEGER NOT NULL CHECK (minutes BETWEEN 5 AND 480), kind TEXT NOT NULL CHECK (kind IN ('study','quiz')),
  score INTEGER CHECK (score BETWEEN 0 AND 100), note TEXT, created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_sessions_user_date ON sessions(user_id, date);
CREATE INDEX IF NOT EXISTS idx_sessions_topic ON sessions(topic_id, date);

-- v2: deadlines, flashcards (SM-2 spaced repetition)
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES profiles(id), course_id INTEGER REFERENCES courses(id),
  title TEXT NOT NULL, due_date TEXT NOT NULL, priority INTEGER NOT NULL DEFAULT 2 CHECK (priority BETWEEN 1 AND 3),
  est_minutes INTEGER NOT NULL DEFAULT 60 CHECK (est_minutes BETWEEN 5 AND 1440), done INTEGER NOT NULL DEFAULT 0, completed_at TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_tasks_user_due ON tasks(user_id, due_date);
CREATE TABLE IF NOT EXISTS decks (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES profiles(id), name TEXT NOT NULL, color TEXT NOT NULL DEFAULT '#FFD93D',
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS cards (
  id INTEGER PRIMARY KEY, deck_id INTEGER NOT NULL REFERENCES decks(id), user_id INTEGER NOT NULL REFERENCES profiles(id),
  front TEXT NOT NULL, back TEXT NOT NULL, ease REAL NOT NULL DEFAULT 2.5, interval INTEGER NOT NULL DEFAULT 0, reps INTEGER NOT NULL DEFAULT 0,
  lapses INTEGER NOT NULL DEFAULT 0, due_date TEXT NOT NULL, last_reviewed TEXT, created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_cards_user_due ON cards(user_id, due_date);
