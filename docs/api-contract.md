# ACTION OS API contract

The API uses JSON. All timestamps are ISO 8601 UTC strings. Supply a stable
user_id per person. This prototype accepts IDs from the client and does not
provide authentication.

## GET /api/health

No request body. Checks the local database.

```json
{"status":"ok"}
```

## POST /api/chat

Request

```json
{"user_id":"student-1","message":"Study two chapters in 90 minutes today"}
```

The server detects English and Telugu script from the current message first.
An optional `response_language` of `en-IN` or `te-IN` is a hint for unclear
messages. The saved preference is the next fallback, followed by English.
Telugu responses use Telugu script.

For follow-up questions, send up to 12 previous turns in `history`. Each turn
has a `user` or `assistant` role and a content string of up to 8000 characters.
The browser keeps this history in memory until the page is refreshed.

```json
{"user_id":"student-1","message":"60 minutes","history":[{"role":"user","content":"Plan my Python study"},{"role":"assistant","content":"How much time do you have?"}]}
```

Response

```json
{
  "reply":"Here is a proposed study plan. Review it before saving.",
  "plan_id":1,
  "plan":{
    "id":1,
    "user_id":"student-1",
    "status":"proposed",
    "created_at":"2026-12-25T10:00:00Z",
    "available_minutes":90,
    "tasks":[
      {"title":"Study chapter one","minutes":40,"priority":"high"},
      {"title":"Take a break","minutes":10,"priority":"low"},
      {"title":"Study chapter two","minutes":40,"priority":"high"}
    ]
  }
}
```

The server stores the proposal and returns its ID in `plan_id` and `plan.id`.
The tasks shown in the proposal are not saved task records yet.
Daily plan requests produce a plan for today. The reply explains that recurring
schedules are not yet supported. A stated daily budget is allocated across
today's tasks and breaks.

The model may ask for clarification instead of proposing tasks. In that case
`plan_id` and `plan` are null and `reply` contains the question. Send the
clarification in a new chat request with the previous turns in `history`.

`available_minutes` is the time budget extracted from the user's message,
or null when no budget was given. The server checks the sum of all task
minutes, including breaks, against this value before saving the proposal.
The model gets one retry with the total and limit if the plan is too long.
When an explicit budget leaves unused time, the server distributes the
remaining minutes across learning activities while preserving break durations.
Repeated break titles receive numbered labels. Other duplicate task titles
remain invalid.

A reply in the wrong language gets one retry. If that retry fails or also
uses the wrong language, a valid plan is returned with a short reply in the
requested language. Rejected attempts are logged with their validation reason.

## POST /api/plans/{plan_id}/approve

Request

```json
{"user_id":"student-1"}
```

Response

```json
{
  "plan_id":1,
  "status":"approved",
  "tasks":[
    {"id":1,"user_id":"student-1","plan_id":1,"title":"Study chapter one","minutes":40,"priority":"high","status":"pending","created_at":"2026-12-25T10:01:00Z"},
    {"id":2,"user_id":"student-1","plan_id":1,"title":"Take a break","minutes":10,"priority":"low","status":"pending","created_at":"2026-12-25T10:01:00Z"},
    {"id":3,"user_id":"student-1","plan_id":1,"title":"Study chapter two","minutes":40,"priority":"high","status":"pending","created_at":"2026-12-25T10:01:00Z"}
  ]
}
```

Use the returned `plan_id` in the URL and the same `user_id` in the body.
Approval is atomic and repeatable. A repeated approval returns the same tasks
without creating duplicates. A missing plan or a different user ID returns 404.
The client supplies the ID in this prototype. Authentication is required to
establish who owns an ID in a deployed application.

## GET /api/tasks?user_id=student-1

No request body. Response

```json
[
  {"id":1,"user_id":"student-1","plan_id":1,"title":"Study chapter one","minutes":40,"priority":"high","status":"pending","created_at":"2026-12-25T10:01:00Z"}
]
```

The list contains only saved tasks for the supplied user ID. Proposed plans
are excluded until approved. An unknown user has an empty list. Task records
also include `scheduled_at`, which is null unless the task was rescheduled.

## Focus sessions

Each user can have one open session, including a paused session or one waiting
for check-in. Starting requires a saved task in `pending` or `partly_done`
status. The server records UTC timestamps and calculates elapsed time. A
session that reaches its duration moves to `awaiting_confirmation` on the next
focus or task request. Ending early has the same check-in requirement.

### POST /api/focus/start

```json
{"user_id":"student-1","task_id":1,"planned_minutes":25}
```

`planned_minutes` is optional and defaults to the task duration. The response
contains a session as shown below.

```json
{"session":{"id":1,"user_id":"student-1","task_id":1,"task_title":"Study chapter one","planned_minutes":25,"state":"active","started_at":"2026-12-25T10:05:00Z","running_since":"2026-12-25T10:05:00Z","ended_at":null,"elapsed_seconds":0,"remaining_seconds":1500}}
```

### GET /api/focus?user_id=student-1

Returns the current open session in the same shape, or `{"session":null}`.
Use this endpoint after a page refresh to restore the timer or check-in.

### POST /api/focus/{session_id}/pause
### POST /api/focus/{session_id}/resume
### POST /api/focus/{session_id}/end

Each accepts `{"user_id":"student-1"}` and returns the session shape above.
Pause sets `state` to `paused` and clears `running_since`. Resume sets it to
`active` with a new `running_since`. End sets `awaiting_confirmation` and
records `ended_at`. The task remains unconfirmed until check-in.

### POST /api/focus/{session_id}/check-in

```json
{"user_id":"student-1","outcome":"completed"}
```

Other outcomes are `partly_done` and `reschedule`. Rescheduling requires a
future timezone-aware `scheduled_at`, for example
`{"user_id":"student-1","outcome":"reschedule","scheduled_at":"2026-12-26T10:00:00Z"}`.
It returns the updated task and closes the session.

```json
{"session_id":1,"status":"ended","task":{"id":1,"user_id":"student-1","plan_id":1,"title":"Study chapter one","minutes":40,"priority":"high","status":"completed","created_at":"2026-12-25T10:01:00Z","scheduled_at":null}}
```

Unknown tasks or sessions return 404. Conflicting session states return 409.
Invalid schedules return 422. The client supplied user ID remains the
prototype's identity mechanism.

## GET /api/progress?user_id=student-1

Returns progress for the supplied user. An account with no saved tasks or
sessions has `has_data: false` and an empty session list.

```json
{
  "has_data":true,
  "completed_tasks":2,
  "open_tasks":3,
  "awaiting_confirmation_tasks":1,
  "total_focus_minutes":42.5,
  "today":{
    "date":"2026-12-26",
    "timezone":"Asia/Kolkata",
    "sessions":[
      {"id":4,"task_id":5,"task_title":"Study chapter one","state":"ended","started_at":"2026-12-25T19:00:00Z","elapsed_seconds":900}
    ]
  }
}
```

Open tasks include pending, in-progress and partly-done tasks. Tasks awaiting
confirmation are counted separately. Total focus minutes include all sessions
and exclude paused time. Today's sessions are those **started** on the current
IST date, even if they cross midnight. Session timestamps remain in UTC.
Active elapsed time is included up to the planned duration.

## Errors

Invalid requests return 422 with a JSON detail object. Missing plans return
404 with `{"detail":"Plan not found"}`. Missing Sarvam configuration or an
unavailable provider returns 503 with `{"detail":"Planning service unavailable"}`.
An invalid model response after one retry returns 502 with
`{"detail":{"code":"plan_generation_failed","message":"We couldn't create your plan this time. Please try again."}}`.
If the retry still exceeds the time budget, the API returns 502 with a detail
object such as `{"message":"Plan exceeds available time","total_minutes":190,"available_minutes":180}`.

## Integration

The client displays the proposal, then calls the approval endpoint after the
user approves. Refresh the task list after approval. Start focus from a saved
task, restore the session on refresh, and request a check-in after ending it.
Voice input enters the same chat flow after the user reviews the transcript.

## POST /api/voice/transcribe

Send a multipart form with `user_id`, `file`, and optional `language_code`
of `unknown`, `en-IN`, or `te-IN`. The default is `unknown`. Saaras v4
transcribes in code-mix mode to preserve Indic script. The app accepts clips
up to 8 MB. Sarvam's REST endpoint accepts up to 30 seconds and formats
including WebM, WAV, MP3, M4A and OGG. The browser stops recording at 28 seconds.
Longer recordings must be split before upload.

The optional `recorded_seconds` field is the browser's elapsed recording
time. The server decodes audio to measure its actual duration, rejects clips
shorter than 0.2 seconds or longer than 30 seconds, and sends the provider a
canonical MIME type. In particular, `audio/webm;codecs=opus` and
`audio/mp4;codecs=opus` are forwarded as `audio/webm` and `audio/mp4`.
The encoded audio remains unchanged. The API logs upload metadata and
redacted provider errors through the Uvicorn logger.

```json
{"transcript":"I have 20 minutes to study.","language_code":"en-IN"}
```

The transcript is returned for editing. It is sent to `/api/chat` only when
the user submits it. Audio is not stored in SQLite.

## POST /api/voice/synthesize

```json
{"user_id":"student-1","text":"Here is your plan.","language_code":"en-IN"}
```

The response contains an ordered `audios` array of base64 WAV clips and
`"format":"wav"`. The backend uses Bulbul v4 Flash with
`simran_en_customer` for English and `kavitha_te_conversation` for Telugu.
Long replies are split into requests below the 2,500-character REST limit.
Speech service failures return 503. Text entry and reading remain available.

See Sarvam's [Saaras guide](https://docs.sarvam.ai/api/api-guides-tutorials/models/saaras)
and [Bulbul guide](https://docs.sarvam.ai/api/api-guides-tutorials/models/bulbul)
for provider limits and formats.

## AI Memory

### GET /api/memory?user_id=student-1

Returns the saved preferences for this local user. Unset values and
`updated_at` are null when no preferences have been saved.

```json
{"preferred_language":"en-IN","focus_minutes":25,"daily_available_minutes":90,"updated_at":"2026-12-25T10:00:00Z"}
```

### PUT /api/memory

Replace the user's preferences after explicit confirmation. At least one
preference must be set. Omitted or null fields clear that preference.

```json
{"user_id":"student-1","confirmed":true,"preferred_language":"en-IN","focus_minutes":25,"daily_available_minutes":90}
```

The response has the same shape as GET. Language is `en-IN` or `te-IN`,
focus duration is 1–180 minutes and daily availability is 1–1440 minutes.
Unconfirmed or invalid requests return 422.

### DELETE /api/memory?user_id=student-1

Deletes that user's preferences and returns `{"deleted":true}`. Repeating
the request is safe. The UI asks for confirmation before deletion.

New chat plans receive the saved preferences. Explicit language and time
budgets in the request take precedence. When the model returns no time budget,
the saved daily availability is used as the limit for a proposed plan.
No preferences are inferred or saved from chat automatically.

## Calendar and habits

Calendar dates and daily habit check-ins use Asia/Kolkata. Event and task
timestamps are stored in UTC. Calendar ranges use an inclusive start and
exclusive end, up to 93 days.

- `GET /api/calendar?user_id=student-1&start=2026-12-01&end=2027-01-01`
  returns `{"start":"2026-12-01","end":"2027-01-01","events":[],"tasks":[]}`.
  Events overlapping the range and tasks scheduled within it are included.
- `POST /api/calendar/events` and `PUT /api/calendar/events/{id}` accept
  `{"user_id":"student-1","title":"Meeting","starts_at":"2026-12-25T09:00:00+05:30","ends_at":"2026-12-25T10:00:00+05:30"}`
  and return the saved event. End must follow start.
- `DELETE /api/calendar/events/{id}?user_id=student-1` returns `{"deleted":true}`.
- `PATCH /api/calendar/tasks/{id}` accepts
  `{"user_id":"student-1","scheduled_at":"2026-12-25T09:00:00+05:30"}`.
  Set `scheduled_at` to null to unschedule. The response is the saved task.
- `GET /api/habits?user_id=student-1` returns
  `{"today":"2026-12-25","habits":[]}` for an empty workspace.
- `POST /api/habits` and `PUT /api/habits/{id}` accept
  `{"user_id":"student-1","title":"Read"}` and return the habit with
  `id`, `user_id`, `title`, `created_at`, `checked_today`, `streak` and
  `checkin_dates`.
- `PUT /api/habits/{id}/check-in` accepts
  `{"user_id":"student-1","checked":true}` or false to undo today.
  A streak counts consecutive days ending today or yesterday.
- `DELETE /api/habits/{id}?user_id=student-1` deletes the habit and its
  check-ins and returns `{"deleted":true}`.

## My Workspace

`GET /api/workspace?user_id=student-1` returns `{"folders":[],"notes":[]}`
when empty. Folder records have `id`, `user_id`, `title`, and `created_at`.
Notes also have `folder_id` (nullable), `content`, `pinned`, and `updated_at`.

- `POST /api/workspace/folders` and `PUT /api/workspace/folders/{id}`
  accept `{"user_id":"student-1","title":"Study"}`.
- `POST /api/workspace/notes` and `PUT /api/workspace/notes/{id}`
  accept `{"user_id":"student-1","title":"Reading","content":"Chapter 1","folder_id":1,"pinned":false}`.
  Folder IDs must belong to the same user. A null folder ID means Unfiled.
- `DELETE /api/workspace/folders/{id}?user_id=student-1` moves notes to Unfiled.
- `DELETE /api/workspace/notes/{id}?user_id=student-1` deletes the note.
  Both delete endpoints return `{"deleted":true}`.

The progress response includes `week`, seven IST dates ending today. Each
entry contains `date`, `focus_minutes`, `sessions` and `tasks_created`.
Focus time is attributed to the session's start date. Task counts refer to
creation dates, and are not a completion history.

## Workspace extensions

All requests use the same local `user_id`. For writes, include it in the JSON
body. For reads and deletes, use the `user_id` query parameter. Timestamps
are UTC. The calendar and reports group days in Asia/Kolkata.

| Method and path | Request fields besides user_id | Response |
| --- | --- | --- |
| GET /api/overview | none | Daily counts, schedule, priorities, habits and goals |
| GET /api/search | query `q` | Matching items with kind, id, title and page |
| POST /api/tasks | title, minutes, priority, optional due_date | Saved task |
| GET /api/organize/{kind} | none | Projects or goals with milestones, tasks and progress |
| POST /api/organize/{kind} | title, description, due_date, priority, status, period | Created collection |
| PUT /api/organize/{kind}/{id} | same fields | Updated collection |
| DELETE /api/organize/{kind}/{id} | none | deleted flag |
| POST /api/organize/{kind}/{id}/milestones | title, due_date, completed | Updated collection |
| PUT /api/organize/{kind}/{id}/milestones/{mid} | same fields | Updated collection |
| DELETE /api/organize/{kind}/{id}/milestones/{mid} | none | deleted flag |
| PUT or DELETE /api/organize/{kind}/{id}/tasks/{task_id} | none | Updated collection or deleted flag |
| GET, PUT /api/tasks/{id}/dependencies | PUT: depends_on | Prerequisite task list |
| DELETE /api/tasks/{id}/dependencies/{depends_on} | none | deleted flag |
| GET, PUT /api/tasks/{id}/category | PUT: category or null | category |
| GET /api/reschedule | none | Missed tasks and suggested times or blockers |
| POST /api/reschedule/{id}/accept | scheduled_at | Updated task, or conflict error |
| GET /api/notifications | none | enabled and notifications |
| PUT /api/notifications/settings | enabled | enabled |
| POST /api/notifications/read-all | none | updated flag |
| POST /api/notifications/{id}/read | none | updated flag |
| POST /api/notifications/{id}/snooze | until | updated flag |
| DELETE /api/notifications/{id} | none | deleted flag |
| POST /api/calendar/conflicts | starts_at, ends_at, optional event_id and task_id | Overlapping item titles |
| GET, POST /api/routines | POST: title, category, steps, time_of_day, reminder | List or created routine |
| PUT, DELETE /api/routines/{id} | PUT: same fields | Updated routine or deleted flag |
| POST /api/routines/suggest | goal | Unsaved routine draft |
| GET /api/focus/history | none | Sessions with notes and distraction counts |
| GET, PUT /api/focus/{id}/details | PUT: notes, distractions | Session details |
| POST /api/focus/{id}/cancel | none | cancelled flag |
| GET /api/review or /api/review.csv | none | Weekly report JSON or CSV |
| POST /api/review/summary | none | AI review of recorded metrics |
| GET, POST /api/automations | POST: title, trigger_type, enabled | Rule list or created rule |
| PUT, DELETE /api/automations/{id} | PUT: same fields | Updated rule or deleted flag |
| POST /api/automations/run | none | Number of newly created suggestions |
| GET /api/automations/history | none | Recorded rule executions |
| POST /api/workspace/notes/{id}/suggest | none | Unsaved summary and actions |
| POST /api/workspace/notes/{id}/propose | tasks | Proposed plan ID and tasks |
| POST /api/organize/goals/{id}/suggest | none | Unsaved milestones, tasks, resources and criteria |
| POST /api/organize/goals/{id}/apply | reviewed milestones and tasks | Updated goal and saved tasks |

`kind` is `projects` or `goals`. Note writes also accept `archived` and
`tags`. Event creation accepts `recurrence` (none, daily or weekly) and
`occurrences` (1–52). Recurring events are stored as individual occurrences.

Example reviewed reschedule request

```json
{"user_id":"student-1","scheduled_at":"2026-12-30T10:00:00Z"}
```

The response is the updated task. A conflicting time or unfinished prerequisite
returns 409. Suggestions never move tasks until accepted.

Example project creation request

```json
{"user_id":"student-1","title":"Python study","description":"Practice","due_date":null,"priority":"high","status":"active"}
```

Example response

```json
{"id":1,"user_id":"student-1","title":"Python study","description":"Practice","due_date":null,"priority":"high","status":"active","created_at":"2026-12-29T10:00:00Z","updated_at":"2026-12-29T10:00:00Z","milestones":[],"tasks":[],"progress":0}
```

Notification and automation evaluation runs while the app is open with browser
reminders enabled, when Notifications opens, or when explicitly evaluated.
There is no background server scheduler. AI note actions use the existing
plan approval endpoint after the user reviews them.

## POST /api/overview/briefing

Request `{"user_id":"student-1"}`. Generates a read-only AI summary of recorded
daily activity. Response contains `summary` and `next_action` strings.
