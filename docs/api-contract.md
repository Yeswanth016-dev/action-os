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
The model may ask for clarification instead of proposing tasks. In that case
`plan_id` and `plan` are null and `reply` contains the question. Send the
clarified goal in a new chat request.

`available_minutes` is the time budget extracted from the user's message,
or null when no budget was given. The server checks the sum of all task
minutes, including breaks, against this value before saving the proposal.
The model gets one retry with the total and limit if the plan is too long.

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
are excluded until approved. An unknown user has an empty list.

## Errors

Invalid requests return 422 with a JSON detail object. Missing plans return
404 with `{"detail":"Plan not found"}`. Missing Sarvam configuration or an
unavailable provider returns 503 with `{"detail":"Planning service unavailable"}`.
An invalid model response returns 502 with
`{"detail":"Invalid planning response"}`.
If the retry still exceeds the time budget, the API returns 502 with a detail
object such as `{"message":"Plan exceeds available time","total_minutes":190,"available_minutes":180}`.

## Integration

The client displays the proposal, then calls the approval endpoint after the
user approves. Refresh the task list after approval. Focus sessions, voice and
agent tools are outside this release.
