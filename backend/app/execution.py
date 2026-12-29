"""Reviewed scheduling suggestions and local notification history."""
from datetime import datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, Field

from .main import IST, UserRequest, database, utc_datetime, utc_now, utc_string

router = APIRouter()
UserId = Annotated[str, Query(min_length=1, max_length=128)]
OPEN = ("pending", "partly_done")


class ScheduleChoice(UserRequest):
    scheduled_at: AwareDatetime


class Dependency(UserRequest):
    depends_on: int = Field(gt=0)


class Snooze(UserRequest):
    until: AwareDatetime


class NotificationSettings(UserRequest):
    enabled: bool


def task_row(db, user, task_id):
    row = db.execute("SELECT * FROM os_tasks WHERE user_id = ? AND id = ?", (user, task_id)).fetchone()
    if not row:
        raise HTTPException(404, "Task not found")
    return row


def dependencies(db, user, task_id):
    return [dict(row) for row in db.execute("""SELECT t.* FROM os_task_dependencies d
        JOIN os_tasks t ON t.id = d.depends_on AND t.user_id = d.user_id
        WHERE d.user_id = ? AND d.task_id = ?""", (user, task_id))]


@router.get("/api/tasks/{task_id}/dependencies")
def list_dependencies(task_id: int, user_id: UserId):
    with database() as db:
        task_row(db, user_id, task_id)
        return dependencies(db, user_id, task_id)


@router.put("/api/tasks/{task_id}/dependencies")
def add_dependency(task_id: int, request: Dependency):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        task_row(db, request.user_id, task_id)
        task_row(db, request.user_id, request.depends_on)
        pending, seen = [request.depends_on], set()
        while pending:
            current = pending.pop()
            if current == task_id:
                raise HTTPException(422, "Task dependencies cannot form a cycle")
            if current not in seen:
                seen.add(current)
                pending.extend(row["id"] for row in dependencies(db, request.user_id, current))
        db.execute("INSERT OR IGNORE INTO os_task_dependencies VALUES (?, ?, ?)",
                   (request.user_id, task_id, request.depends_on))
        return dependencies(db, request.user_id, task_id)


@router.delete("/api/tasks/{task_id}/dependencies/{depends_on}")
def remove_dependency(task_id: int, depends_on: int, user_id: UserId):
    with database() as db:
        task_row(db, user_id, task_id)
        db.execute("DELETE FROM os_task_dependencies WHERE user_id = ? AND task_id = ? AND depends_on = ?",
                   (user_id, task_id, depends_on))
    return {"deleted": True}


def occupied(db, user, except_id):
    blocks = [(datetime.fromisoformat(r["starts_at"]), datetime.fromisoformat(r["ends_at"])) for r in
              db.execute("SELECT * FROM os_calendar_events WHERE user_id = ?", (user,))]
    blocks += [(datetime.fromisoformat(r["scheduled_at"]),
                datetime.fromisoformat(r["scheduled_at"]) + timedelta(minutes=r["minutes"])) for r in
               db.execute("""SELECT * FROM os_tasks WHERE user_id = ? AND id != ? AND scheduled_at IS NOT NULL
               AND status != 'completed'""", (user, except_id))]
    return sorted(blocks)


def conflicts(blocks, start, minutes):
    end = start + timedelta(minutes=minutes)
    return any(start < b and end > a for a, b in blocks)


@router.get("/api/reschedule")
def suggestions(user_id: UserId):
    now = utc_datetime()
    with database() as db:
        rows = db.execute("""SELECT * FROM os_tasks WHERE user_id = ? AND status IN ('pending', 'partly_done')
            AND scheduled_at IS NOT NULL ORDER BY scheduled_at""", (user_id,)).fetchall()
        results = []
        for row in rows:
            start = datetime.fromisoformat(row["scheduled_at"])
            if start + timedelta(minutes=row["minutes"]) > now:
                continue
            deps = [d for d in dependencies(db, user_id, row["id"]) if d["status"] != "completed"]
            blocks = occupied(db, user_id, row["id"])
            candidate = now.astimezone(IST).replace(second=0, microsecond=0) + timedelta(minutes=1)
            if candidate.minute % 15:
                candidate += timedelta(minutes=15 - candidate.minute % 15)
            suggestion = None
            for _ in range(7 * 24 * 4) if row["minutes"] <= 720 else []:
                day_start = datetime.combine(candidate.date(), time(9), IST)
                day_end = datetime.combine(candidate.date(), time(21), IST)
                if candidate >= day_end or candidate + timedelta(minutes=row["minutes"]) > day_end:
                    candidate = day_start + timedelta(days=1)
                elif candidate < day_start:
                    candidate = day_start
                if not conflicts(blocks, candidate, row["minutes"]):
                    suggestion = utc_string(candidate)
                    break
                candidate += timedelta(minutes=15)
            results.append({"task": dict(row), "reason": "Scheduled time has passed",
                            "suggested_at": suggestion if not deps else None,
                            "blocked_by": [{"id": d["id"], "title": d["title"]} for d in deps]})
        return results


@router.post("/api/reschedule/{task_id}/accept")
def accept_suggestion(task_id: int, request: ScheduleChoice):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = task_row(db, request.user_id, task_id)
        if row["status"] not in OPEN:
            raise HTTPException(409, "Only open tasks can be rescheduled")
        if request.scheduled_at <= utc_datetime():
            raise HTTPException(422, "Choose a future time")
        if any(d["status"] != "completed" for d in dependencies(db, request.user_id, task_id)):
            raise HTTPException(409, "Complete task dependencies first")
        if conflicts(occupied(db, request.user_id, task_id), request.scheduled_at, row["minutes"]):
            raise HTTPException(409, "That time conflicts with another task or event")
        db.execute("UPDATE os_tasks SET scheduled_at = ? WHERE id = ? AND user_id = ?",
                   (utc_string(request.scheduled_at), task_id, request.user_id))
        return dict(task_row(db, request.user_id, task_id))


def sync_notifications(db, user):
    settings = db.execute("SELECT enabled FROM os_notification_settings WHERE user_id = ?", (user,)).fetchone()
    if settings and not settings["enabled"]:
        return
    now = utc_datetime()
    entries = []
    for row in db.execute("SELECT * FROM os_tasks WHERE user_id = ? AND status IN ('pending', 'partly_done')", (user,)):
        if row["due_date"] and row["due_date"] <= now.astimezone(IST).date().isoformat():
            entries.append((f"deadline:{row['id']}:{row['due_date']}", "deadline", f"Due: {row['title']}"))
        if row["scheduled_at"] and datetime.fromisoformat(row["scheduled_at"]) + timedelta(minutes=row["minutes"]) <= now:
            entries.append((f"overdue:{row['id']}:{row['scheduled_at']}", "overdue", f"Reschedule: {row['title']}"))
    for row in db.execute("SELECT * FROM os_milestones WHERE user_id = ? AND completed = 0 AND due_date <= ?",
                          (user, now.astimezone(IST).date().isoformat())):
        entries.append((f"milestone:{row['id']}:{row['due_date']}", "milestone", f"Milestone due: {row['title']}"))
    for row in db.execute("SELECT * FROM os_routines WHERE user_id = ? AND reminder = 1 AND time_of_day IS NOT NULL", (user,)):
        local = now.astimezone(IST)
        if local.strftime("%H:%M") >= row["time_of_day"]:
            entries.append((f"routine:{row['id']}:{local.date()}", "routine", f"Routine: {row['title']}"))
    for row in db.execute("SELECT * FROM os_calendar_events WHERE user_id = ?", (user,)):
        start = datetime.fromisoformat(row["starts_at"])
        if now <= start <= now + timedelta(minutes=30):
            entries.append((f"event:{row['id']}:{row['starts_at']}", "event", f"Upcoming event: {row['title']}"))
    for row in db.execute("SELECT * FROM os_focus_sessions WHERE user_id = ? AND state = 'awaiting_confirmation'", (user,)):
        entries.append((f"focus:{row['id']}", "focus", "Focus session needs a check-in"))
    for key, category, title in entries:
        db.execute("""INSERT OR IGNORE INTO os_notifications
            (user_id, source_key, category, title, created_at) VALUES (?, ?, ?, ?, ?)""",
            (user, key, category, title, utc_string(now)))


@router.get("/api/notifications")
def list_notifications(user_id: UserId):
    with database() as db:
        sync_notifications(db, user_id)
        rows = db.execute("""SELECT * FROM os_notifications WHERE user_id = ? AND (snoozed_until IS NULL OR snoozed_until != '9999-12-31T00:00:00Z') ORDER BY created_at DESC, id DESC""",
                          (user_id,)).fetchall()
        setting = db.execute("SELECT enabled FROM os_notification_settings WHERE user_id = ?", (user_id,)).fetchone()
        now = utc_datetime()
        return {"enabled": bool(setting["enabled"]) if setting else True,
                "notifications": [{**dict(r), "snoozed": bool(r["snoozed_until"] and
                    datetime.fromisoformat(r["snoozed_until"]) > now)} for r in rows]}


@router.put("/api/notifications/settings")
def save_notification_settings(request: NotificationSettings):
    with database() as db:
        db.execute("""INSERT INTO os_notification_settings VALUES (?, ?, ?) ON CONFLICT(user_id)
            DO UPDATE SET enabled = excluded.enabled, updated_at = excluded.updated_at""",
            (request.user_id, request.enabled, utc_now()))
    return {"enabled": request.enabled}


@router.post("/api/notifications/read-all")
def read_all(request: UserRequest):
    with database() as db:
        db.execute("UPDATE os_notifications SET read_at = COALESCE(read_at, ?) WHERE user_id = ?", (utc_now(), request.user_id))
    return {"updated": True}


@router.post("/api/notifications/{notification_id}/read")
def read_notification(notification_id: int, request: UserRequest):
    with database() as db:
        cursor = db.execute("UPDATE os_notifications SET read_at = COALESCE(read_at, ?) WHERE id = ? AND user_id = ?",
                            (utc_now(), notification_id, request.user_id))
        if not cursor.rowcount:
            raise HTTPException(404, "Notification not found")
    return {"updated": True}


@router.post("/api/notifications/{notification_id}/snooze")
def snooze_notification(notification_id: int, request: Snooze):
    if request.until <= utc_datetime():
        raise HTTPException(422, "Snooze time must be in the future")
    with database() as db:
        cursor = db.execute("UPDATE os_notifications SET snoozed_until = ? WHERE id = ? AND user_id = ?",
                            (utc_string(request.until), notification_id, request.user_id))
        if not cursor.rowcount:
            raise HTTPException(404, "Notification not found")
    return {"updated": True}


@router.delete("/api/notifications/{notification_id}")
def delete_notification(notification_id: int, user_id: UserId):
    with database() as db:
        # Retain the source key as a read tombstone so a refresh does not recreate it.
        cursor = db.execute("""UPDATE os_notifications SET read_at = COALESCE(read_at, created_at),
            snoozed_until = '9999-12-31T00:00:00Z' WHERE id = ? AND user_id = ?""", (notification_id, user_id))
        if not cursor.rowcount:
            raise HTTPException(404, "Notification not found")
    return {"deleted": True}
