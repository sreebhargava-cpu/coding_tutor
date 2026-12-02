# Adaptive Coding Tutor

A Python learning workspace combining browser execution, guided debugging, and practice based on each learner's history.

## Features

- **Learner and teacher accounts:** scrypt password hashes, revocable seven-day sessions, per-account progress and browser drafts. Teachers only see students who join their own classrooms.
- **Interruptible Python:** Pyodide runs in a disposable Web Worker. Stop terminates it immediately; a ten-second execution timeout handles infinite loops. Captured output is capped at 50,000 characters per stream. Each run gets a fresh interpreter.
- **Execution visualizer:** replay the first visible test, highlight source lines, inspect variables and the call stack, step forward/back, or play automatically. Line events show state before the line executes; return events show its return value. Recordings are capped at 500 events and variable representations at 300 characters.
- **Adaptive learning path:** concept mastery uses the last ten attempts per category, weighted toward recent attempts and discounted for hint use. Mastery requires two distinct solved problems and an 80% score. Due reviews and unsolved foundational problems receive priority.
- **Mistake notebook:** failed attempts create editable notes with related practice. A successful reattempt schedules revision after 2, 4, 8, 16, then 30 days. New failures make the note due again.
- **Attempt history:** compare two saved submissions in a read-only line diff and save a reflection explaining the fix. The latest 200 attempts are available.
- **Predict the output:** predict first, receive server-checked feedback, then unlock execution. Five curated exercises cover loops, lists, strings, functions, and conditions.
- **Classrooms:** teachers share join codes, assign preset or their own custom problems with optional deadlines, remove assignments, and inspect completion, attempts, hints, and recurring difficulties. Reports only include assigned problems. Learners see their own assignments and completion.
- **Explainable quality feedback:** deterministic AST checks with a visible syntax/naming/structure/line-length rubric. Style scores never claim that a solution is correct.
- **Existing tutoring tools:** 200 preset challenges, custom AI challenge generation, three levels of Socratic hints, contextual explanations, edge-case coaching, and progress analytics.

## Interview curriculum

The library preserves the original 30 problems and adds 170 original exercises across 13 DSA topic groups. Topic/progress filters, combined title/topic search, and 24-card pages make the larger catalog navigable. Every new exercise includes two fixed-answer examples, three additional test cases, three hints, and boundary challenges; linked lists and trees include serialization helpers.

See [CURRICULUM.md](CURRICULUM.md) for coverage, sources, representations, and validation. Rebuild the checked-in catalog with `python scripts/build_curriculum.py`. Restart the backend after upgrading to seed the additional problems; existing attempts, custom problems, and accounts remain intact.

## Setup

Requires Python 3.12+ and Node.js 22.12+ (or Node.js 24).

From the repository root, in Windows PowerShell:

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r backend/requirements-dev.txt
cd frontend
npm ci
npm run build
cd ..
.venv/Scripts/python backend/run.py
```

On macOS/Linux use `.venv/bin/python` instead. Open http://localhost:8000 and create an account. Use a teacher account to create classrooms and a separate learner account to join. No default credentials are shipped.

For development, start the backend as above and run `npm run dev` inside `frontend` in a second terminal. Open http://localhost:3000. `API_TARGET` overrides the development proxy destination if needed.

`npm ci` copies the pinned Python runtime into `frontend/public/python`; builds include these assets and a local Monaco editor. Execution does not require a third-party CDN. Installing dependencies still requires network access.

### Optional AI configuration

Copy `.env.example` to `.env` in the root and supply your Gemini key. `backend/.env` is also supported. Without a key, preset hints and fallback explanations work; custom AI problem generation and custom-problem hints require Gemini. Quality analysis, learning tools, and classrooms work without an AI key.

Code and relevant execution context are sent to Gemini when live tutoring is enabled. Passwords and session credentials are not included in tutor prompts.

### Existing databases

Startup applies an idempotent SQLite migration without deleting old attempts or interactions. Previous shared records are isolated under the reserved `legacy` owner and are not exposed to newly registered accounts. Existing unowned custom problems remain in the database but are not shared with new users. Back up an existing database before upgrading. Fresh installations start with only the preset curriculum.

`DATABASE_URL` defaults to `sqlite:///./coding_tutor.db`, relative to the backend process working directory. Use an absolute SQLite URL to choose a stable local location. Fresh PostgreSQL installations are also supported for online hosting; legacy database upgrades currently support SQLite. Moving local records to PostgreSQL requires an explicit import.

## Verification

```powershell
.venv/Scripts/python -m pytest backend/tests -q
cd frontend
npm run build
npx playwright install chromium
$env:TEST_PYTHON = (Resolve-Path ../.venv/Scripts/python.exe).Path
npm run test:e2e
npm run test:production
```

On macOS/Linux run `TEST_PYTHON=../.venv/bin/python npm run test:e2e` for the last command.

Backend tests create a fresh temporary SQLite database for each test. Browser tests start isolated servers on ports 8317 and 3317, use `frontend/test-browser.db`, and exercise the actual Pyodide worker. They cover accounts, saved code, submissions, tracing, prediction, history/reflections, classrooms, infinite-loop cancellation, timeout recovery, expected exceptions, input, and output limits. GitHub Actions runs the API tests, frontend build, and browser suite.

## Deployment boundaries

For free online hosting with a persistent Neon PostgreSQL database, see [DEPLOYMENT.md](DEPLOYMENT.md) and the root `render.yaml`. Hosting keeps the Gemini key on the server and lets laptops share accounts and progress through one HTTPS URL. Free services sleep when idle and have usage limits.

Use HTTPS and a reverse proxy with login/API rate limits for public deployment. Sessions are bearer tokens in browser local storage; use trusted dependencies and a restrictive script policy. Classroom statistics represent browser practice results, not tamper-proof examination grades. The worker isolates execution between runs and keeps it off the UI thread; it is not a security boundary for hostile code or a hard memory quota. Password recovery, email verification, and managed production hosting are outside this release.
