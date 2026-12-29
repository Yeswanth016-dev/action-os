# ACTION OS

ACTION OS turns everyday goals into plans, saved tasks and focus sessions.

## The problem

Students and individuals often know what they want to finish but struggle to
break it into manageable steps and follow through. ACTION OS lets them review a
plan, focus on one task and record what happened afterward.

## What works today

- **Command Center** accepts a goal and displays a proposed plan for approval.
  Tasks are saved only after approval. Plans respect the time budget returned
  by the model, including breaks.
- **Voice** records short clips for Saaras v4 transcription. Review and edit the
  transcript before sending it to the same chat planner. Play English or Telugu
  replies with Bulbul v4 Flash. Typing and reading remain available if speech fails.
- **My Tasks** lists saved tasks for the current local user and can start a focus
  session.
- **Focus Mode** supports start, pause, resume and end. The server tracks elapsed
  time, so the countdown can be restored after a refresh. Check in as completed,
  partly done or reschedule after ending a session.
- **Insights** shows seven-day focus activity and task creation counts alongside current totals.
- **Progress** shows completed, open and awaiting-confirmation tasks, total
  focus minutes and sessions started today in IST. It uses saved workspace data.
- **Calendar** displays scheduled tasks and events in IST, with event editing and task scheduling.
- **Habits** supports daily check-ins, editing, deletion and streaks calculated from recorded days.
- **My Workspace** supports notes, folders, search and pinning. Deleting a folder keeps its notes in Unfiled.
- **Settings** controls the opening page and reduced motion for this browser.
- **AI Memory** lets you view, confirm, edit and delete preferred language, focus duration and daily availability. Confirmed preferences are used in new plans.
- **SQLite** stores proposals, approved tasks, focus sessions and confirmed preferences across restarts.
  The API contract is in [docs/api-contract.md](docs/api-contract.md).

## How Sarvam is used

The FastAPI backend calls `sarvam-105b` through the official `sarvamai` Python
SDK. It requests structured JSON, validates the plan and checks its task
minutes against the extracted time budget. Invalid or over-budget output gets
one retry. A missing key or unavailable planning service returns an error.
The browser does not receive the Sarvam key.

## Local setup

Use Python 3.12 and Node.js 20.19 or newer. Run the following from the
`action-os` directory.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
cp -n .env.example .env
```

Set `SARVAM_API_KEY` in `.env` to your Sarvam key. The default
`DATABASE_URL=sqlite:///./action_os.db` places the database in the project
root. Relative SQLite paths are resolved from that root.

### Run the API

From `action-os` with the virtual environment activated

```sh
python -m uvicorn app.main:app --app-dir backend --env-file .env --reload
```

The API listens at http://127.0.0.1:8000 and its interactive documentation is at
http://127.0.0.1:8000/docs.

### Run the frontend

In a second terminal, from `action-os`

```sh
cd frontend
npm ci
npm run dev
```

The development command starts the local API if it is not already running,
using the project virtual environment and existing database. It waits for
API health before starting Vite. An already-running API is reused. Use
`npm run dev:ui` for Vite alone when managing the API separately.

Open http://localhost:5173. Vite proxies `/api` to
`http://127.0.0.1:8000` by default. If the API runs on another port, set
`ACTION_OS_API_URL` when starting Vite.

```sh
ACTION_OS_API_URL=http://127.0.0.1:8001 npm run dev
```

### Tests and build

From `action-os` with the virtual environment activated

```sh
cd backend
python -m pytest -q
```

The backend tests use temporary databases and a simulated planner. To build
the frontend, run `npm run build` from `frontend`. Run `npm test` there
for development startup tests.

## Known limits

- There is no login or authentication. The browser stores a local user ID in
  local storage and sends it with requests. IDs are not proof of identity.
- Focus expiry is recorded when the API next checks the session. There are no
  background notifications.
- Conversation history is not retained across page reloads. Memory stores only
  the three explicitly confirmed preferences.
- Voice recordings are limited to 28 seconds in the browser. Microphone access
  requires browser permission and localhost or a secure origin.
- Deployment is not configured.

The long-term product vision is preserved in [docs/ROADMAP.md](docs/ROADMAP.md).
The supplied text ends during section 10.

## Workspace expansion

The workspace also includes Projects & Goals, global search (Cmd/Ctrl+K),
manual task creation, reviewed rescheduling suggestions, local notifications,
routines, focus presets and session notes, weekly reports with CSV export,
time categories, achievements, and user-enabled notification automation rules.
Notes support tags, archiving, templates and opt-in autosave. Goal and note
assistants produce drafts for review before saving. AI reviews and suggestions
require the configured Sarvam key.

Calendar recurrence creates a bounded set of individual events. Dragging a
scheduled item to a day opens an edit form for confirmation. Browser reminders
require explicit permission and the app to remain open. Automation rules run
when evaluated or while browser reminders are enabled. There is no background
server scheduler or external calendar synchronization.

See [the product assessment](docs/PRODUCT-PLAN.md) for the phased scope and
remaining work, and [the API contract](docs/api-contract.md) for the endpoints.
