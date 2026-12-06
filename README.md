<div align="center">

# StudyBuddy

### Study planner, exam readiness model, spaced-repetition flashcards and a trained chatbot

Log what you study and StudyBuddy estimates how ready you are for every topic, plans your week, schedules flashcard reviews, enforces six study rules and lets you do almost everything by chatting with **StudyBot**.

![CI](https://github.com/YOUR_USERNAME/studybuddy/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

</div>

<p align="center">
  <img src="screenshots/today.png" alt="StudyBuddy Today page with readiness, streak, plan, deadlines and heatmap" width="900">
</p>

> After pushing to GitHub, replace `YOUR_USERNAME` in the CI badge with your GitHub username.

---

## What it does

- **Readiness score per topic** (0 to 100) from a gradient boosted model with monotonic constraints.
- **Smart weekly plan** that puts weak and urgent topics first and explains every choice.
- **Courses and topics** with exam countdowns (on track, behind, at risk).
- **Tasks and deadlines** with priority, estimate and a done toggle.
- **Flashcards with SM-2 spaced repetition**: decks, cards, keyboard-driven study mode.
- **Focus timer** that logs a session when it finishes.
- **Progress**: weekly goal chart, readiness trend, time by course, a 12-week heatmap and an editable session history.
- **StudyBot**: a trained offline chatbot that reads and changes your real data.
- **Six business rules (R1 to R6)** enforced on every write, whether it comes from the UI, the API or the chatbot.
- Light and dark mode, responsive down to phone width.

## Full CRUD on every entity

| Entity | Create | Read | Update | Delete |
|---|:-:|:-:|:-:|:-:|
| Profile | `POST /profiles` | `GET /profiles/{id}` | `PATCH /profiles/{id}` | `DELETE /profiles/{id}` |
| Course | `POST /courses` | `GET /courses/{uid}` | `PATCH /courses/{id}` | `DELETE /courses/{id}` |
| Topic | `POST /topics` | `GET /topics/{uid}` | `PATCH /topics/{id}` | `DELETE /topics/{id}` |
| Study session | `POST /sessions` | `GET /sessions/{uid}` | `PATCH /sessions/{id}` | `DELETE /sessions/{id}` |
| Task | `POST /tasks` | `GET /tasks/{uid}` | `PATCH /tasks/{id}` | `DELETE /tasks/{id}` |
| Deck | `POST /decks` | `GET /decks/{uid}` | `PATCH /decks/{id}` | `DELETE /decks/{id}` |
| Card | `POST /cards` | `GET /cards/{uid}` | `PATCH /cards/{id}` | `DELETE /cards/{id}` |

Every one of these has a button in the interface. The chatbot covers the most common ones: creating sessions, tasks, courses, topics and cards, completing and deleting tasks, undoing the last session, and reading plans, progress and tasks.

## The six rules

Violations return HTTP 422 with a message starting with the rule id, for example `[R1] You can't log a session in the future.` The chatbot shows the same message. The full list is also served at `GET /rules` and shown in **Settings**.

| Rule | Name | What it enforces |
|---|---|---|
| **R1** | No future logging | A session can only be dated today or earlier. |
| **R2** | Daily study cap | At most 600 logged minutes per day. When editing a session, its own minutes are excluded from the total. |
| **R3** | Score integrity | A quiz needs a score from 0 to 100; a study session must not have one. |
| **R4** | Exam in the future | An exam date must be today or later when it is set or changed. |
| **R5** | Unique names | Course names are unique per user, topic names per course, deck names per user, case-insensitively. |
| **R6** | Realistic deadlines | A task's due date can't be in the past, and at most 3 open tasks may fall on the same day. |

Rules live in `backend/app/rules.py` and are called from the service layer, so no entry point can bypass them.

## StudyBot

<p align="center">
  <img src="screenshots/bot.png" alt="StudyBot conversation: explaining ACID, adding a task, asking which topic to log" width="900">
</p>

StudyBot runs entirely offline, with no external API.

| Part | How it works |
|---|---|
| Intent classifier | TF-IDF (word 1-2 grams plus character 2-5 grams) with logistic regression, trained at server start on about 1,800 template-generated examples across 27 intents, with typo noise. |
| Entity extraction | Durations ("1h30", "45 min"), scores ("7/10", "80%"), dates ("tomorrow", "friday", "in 3 days", "12 Dec"), priorities, and fuzzy matching of topics, courses, tasks and decks with stemming and aliases (e.g. "ACID", "BST"). |
| Dialogue | Asks follow-up questions for missing details (slot filling), offers quick-reply chips, handles a multi-card quiz mode and lets you interrupt a quiz with another command. |
| Knowledge | TF-IDF retrieval over 32 concept notes (databases, data structures and algorithms, software engineering) for "explain ..." questions, plus study tips. |
| Actions | Log study and quiz sessions and undo the last one; add, complete and delete tasks; add courses, topics and flashcards; plan, readiness, exam, review, progress and rules reports. All through the same service layer and rules as the REST API. |
| Safety | Distress messages get a supportive response with a suggestion to contact someone you trust or local emergency services. |

Quality: about **95% accuracy on a held-out split** and **93 of 94** on a separate hand-written set of unseen phrasings (`backend/tests/nlu_cases.py`). Below a confidence of 0.32 the bot says it did not understand and suggests what it can do. Try:

```
I studied normalization for 1h30
add task revise SQL joins due friday
what should I study today
how ready am I for the database exam
explain acid
add card q: What is a view? a: A saved query
quiz me
```

The bot is stateless on the server: the browser sends back a small `state` object so multi-step conversations (slot filling, quizzes) survive restarts.

## Screenshots

<table>
  <tr>
    <td width="50%"><img src="screenshots/courses.png" alt="Courses and topics with readiness and edit buttons"><p align="center"><sub><b>Courses</b>: add, edit, delete courses and topics</sub></p></td>
    <td width="50%"><img src="screenshots/tasks.png" alt="Tasks grouped by due date"><p align="center"><sub><b>Tasks</b>: grouped by deadline, rule R6 applied</sub></p></td>
  </tr>
  <tr>
    <td width="50%"><img src="screenshots/flashcards.png" alt="Flashcard decks with due counts"><p align="center"><sub><b>Flashcards</b>: decks, cards and SM-2 review</sub></p></td>
    <td width="50%"><img src="screenshots/plan.png" alt="Seven day plan"><p align="center"><sub><b>Plan</b>: each session explains itself</sub></p></td>
  </tr>
  <tr>
    <td width="50%"><img src="screenshots/progress.png" alt="Progress charts and session history"><p align="center"><sub><b>Progress</b>: charts and editable history</sub></p></td>
    <td width="50%"><img src="screenshots/settings.png" alt="Settings with the six rules listed"><p align="center"><sub><b>Settings</b>: profile and the six rules</sub></p></td>
  </tr>
  <tr>
    <td width="50%"><img src="screenshots/focus.png" alt="Focus timer"><p align="center"><sub><b>Focus</b>: timer that logs a session</sub></p></td>
    <td width="50%"><img src="screenshots/welcome.png" alt="Welcome page"><p align="center"><sub><b>Welcome</b>: demo data or a fresh start</sub></p></td>
  </tr>
</table>

All screenshots use generated demo data.

## How it works

**Readiness model** (`readiness.py`). A gradient boosted classifier receives five features: confidence, a weighted average of your last three quiz scores, the log of total minutes studied, days since last study and number of sessions. It outputs the probability of passing a quiz now. **Monotonic constraints** guarantee that more study, better scores or a more recent review can never lower the estimate. It is trained on simulated histories from a forgetting-curve memory model.

**Planner** (`planner.py`):

```
priority = (1 - readiness) x (importance / 3) x exam urgency x (1 + overdue bonus)
exam urgency = 1 + 2 x exp(-days to exam / 14)
```

Each planned session is added to a virtual history and readiness is re-estimated for the next day, so topics rotate and fading topics return by themselves.

**Flashcards** (`flashcards.py`). SM-2 with four grades: Again, Hard, Good, Easy. The ease factor never drops below 1.3, and a lapse resets the card to due today.

**Exam status.** Expected readiness rises from 15% four weeks out to 75% on exam day. Above the curve is on track, up to 12 points below is behind, further below is at risk.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite, hand-written SVG, plain CSS (paper-and-ink design system) |
| Backend | Python, FastAPI, Pydantic |
| ML / NLP | scikit-learn: HistGradientBoosting (readiness), TF-IDF + logistic regression (StudyBot) |
| Database | SQLite with plain SQL |
| Quality | pytest (42 tests), GitHub Actions CI |

## Architecture

```
React (Vite) --REST/JSON--> FastAPI --> rules.py (R1-R6) --> service.py --> SQLite
                               |
                               +--> readiness.py, planner.py, flashcards.py
                               +--> bot.py --> nlu.py (intents), entities.py, kb.py
```

## Run it locally

**Backend (Windows PowerShell)**
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```
If PowerShell blocks the activate script, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` once and try again.

**Backend (macOS / Linux)**
```bash
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && python -m uvicorn app.main:app --reload
```
The API runs at http://localhost:8000 with docs at http://localhost:8000/docs. The chatbot trains itself in about a second at start-up.

**Frontend (second terminal)**
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 and choose **Start with demo data**.

**Tests**
```bash
cd backend
python -m pytest -q
```

Set `STUDYBUDDY_DB` to use a different database file. If you upgrade from the first version, delete the old `.db` file or let the built-in migration add the new columns and tables.

## API overview

| Area | Endpoints |
|---|---|
| Profiles | `POST /profiles`, `GET/PATCH/DELETE /profiles/{id}` |
| Courses, topics | `GET /courses/{uid}`, `GET /topics/{uid}`, `POST`, `PATCH /{id}`, `DELETE /{id}` |
| Sessions | `POST /sessions`, `GET /sessions/{uid}`, `PATCH/DELETE /sessions/{id}` |
| Tasks | `GET /tasks/{uid}?status=`, `POST /tasks`, `PATCH/DELETE /tasks/{id}` |
| Decks, cards | `GET /decks/{uid}`, `GET /cards/{uid}?deck_id=`, `POST`, `PATCH`, `DELETE` |
| Study | `GET /study/{uid}` (due cards), `POST /cards/{id}/review` |
| Chat | `POST /chat`, `GET /chat/info` (model details and accuracy) |
| Insights | `GET /plan/{uid}`, `/dashboard/{uid}`, `/analytics/{uid}` |
| Reference | `GET /rules`, `GET /meta`, `POST /demo/{uid}` |

## 📁Project structure

```
studybuddy/
├── backend/
│   ├── app/            main, rules, service, bot, nlu, entities, kb, readiness, planner, flashcards, schema.sql
│   └── tests/          API, rules and chatbot tests
├── frontend/src/       App shell, pages, dialogs, styles
├── screenshots/        README images
└── .github/workflows/  CI
```

## Roadmap

- Train the readiness model on real quiz outcomes
- Import and export decks (CSV)
- Calendar export for planned sessions
- Study groups and shared courses
- Docker setup and an online demo

## License

MIT. See [LICENSE](LICENSE).

## 👨‍💻 Author

Nethmi Fernando 