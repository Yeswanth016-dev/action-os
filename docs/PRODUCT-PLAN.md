# ACTION OS product assessment and implementation plan

## Current architecture

The existing application uses React and Vite in `frontend/`, FastAPI in
`backend/app/`, and SQLite in the project directory by default. Vite proxies
`/api` to the local API. Hash routes select pages in the React shell. The browser
stores a workspace ID and display preferences locally. The API persists plans,
tasks, focus sessions, calendar events, habits, notes, folders and planning
preferences in SQLite. Timestamps are stored in UTC and calendar days use IST.

Command Center sends the current message and recent turns to the planning API.
The Sarvam client returns structured plans, which the API checks before storing
a proposal. Explicit approval creates tasks. Focus Studio records sessions
and asks for a check-in before changing task completion. Insights reads recorded
task and focus activity. Voice uses the existing transcription and speech routes.

## Feature inventory

| Area | Current state |
| --- | --- |
| Dashboard | Real task totals and next task, limited schedule and shortcuts |
| Command Center | Planning, clarification, approval, voice and saved preferences |
| Tasks | Approved tasks, status filters and calendar scheduling |
| Focus | Task linked timer, pause, resume, end and check-in |
| Calendar | Month, week and day views, events and scheduled tasks in IST |
| Habits | Daily check-ins, streaks and editing |
| Workspace | Notes, folders, search, pinning and editing |
| Insights | Seven days of focus and task creation, current task totals |
| Memory | Confirmed language, focus duration and daily availability |
| Settings | Opening page and reduced motion in the browser |
| Projects and goals | No dedicated records or views |
| Rescheduling and reminders | Manual scheduling, no suggestion or reminder centre |
| Routines and automation | No saved routines or rules |
| Reports and achievements | Basic Insights, no dedicated review or milestones |
| Knowledge | Plain text notes; no archive or AI note actions |
| Integrations | Sarvam voice and planning; no calendar synchronization |
| Distribution | Local development commands and production frontend build |

The current workspace has no login. A local workspace ID identifies a workspace
in the prototype. Multi-account deployment requires a separate product decision.

## Delivery sequence

1. Apply the charcoal, violet and teal design tokens throughout the existing UI.
2. Add a data backed dashboard briefing, schedule, quick actions and search.
3. Add projects, goals, milestones and links to existing tasks using additive
   tables and explicit forms.
4. Add rescheduling suggestions and reminders with user confirmation.
5. Extend focus presets and session notes, then add routines and habit views.
6. Extend reporting, exports, achievements and time balance from recorded data.
7. Add user controlled automation rules and execution history.
8. Extend preferences and notes, including review before converting notes to tasks.
9. Plan external integrations and backup and restore around the actual local data model.
10. Verify each delivered phase with focused tests, a production build and
    responsive checks. Keep unfinished capabilities out of navigation.

Each phase should preserve the existing routes and records. New tables and
columns should be introduced additively, with tests against an existing database
shape. The supplied master prompt ends during section 26.

## Implementation status

The inventory above records the starting point. The current workspace adds
charcoal design tokens, search and quick actions, project and goal collections,
milestones and task links. Dashboard summaries use saved records. Rescheduling
suggestions require confirmation and account for existing events, tasks and
prerequisites. Notifications and rules run locally when evaluated. Browser
delivery requires permission and an open app.

Focus presets, break timers, session notes, distraction counts, routines,
habit statistics, weekly reports, CSV export, time categories and derived
achievements are available. Notes support tags, archive, templates and opt-in
autosave. Sarvam can suggest goal breakdowns, routines, note actions and weekly
reviews. Suggestions are reviewed before saving.

## Remaining scope

- Calendar timezone is fixed to IST. Recurrence creates individual occurrences
  with a bounded count. Series editing and external calendar synchronization
  remain unimplemented.
- Notifications and automation have no always-running scheduler. Automation
  rules currently create local suggestions only.
- Reports support browser print for PDF and CSV export. Advanced trend charts,
  richer goal planning and proactive coaching remain future work.
- Notes are edited as Markdown text. A rich text editor and rendered preview
  remain future work.
- Settings include accent, reduced motion, opening page and default calendar
  view. Backup and restore, external integrations, account management and
  production deployment remain unimplemented.
- The supplied master prompt ends mid-sentence in section 26.
