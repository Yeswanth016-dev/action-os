"""Calendar and daily habits for the local workspace."""
from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from .main import IST, UserRequest, database, utc_datetime, utc_now, utc_string

router = APIRouter()
UserId = Annotated[str, Query(min_length=1, max_length=128)]


class EventSave(UserRequest):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    recurrence: Literal["none", "daily", "weekly"] = "none"
    occurrences: int = Field(default=1, ge=1, le=52)

    @model_validator(mode="after")
    def valid_range(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("Event end must be after its start")
        return self


class HabitSave(UserRequest):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)


class CheckIn(UserRequest):
    checked: bool


class TaskSchedule(UserRequest):
    scheduled_at: AwareDatetime | None


def require_row(row, kind):
    if row is None:
        raise HTTPException(404, f"{kind} not found")
    return row


@router.get("/api/calendar")
def calendar(start: date, end: date, user_id: UserId):
    if not 0 < (end - start).days <= 93:
        raise HTTPException(422, "Calendar range must be between 1 and 93 days")
    lower = utc_string(datetime.combine(start, time.min, IST))
    upper = utc_string(datetime.combine(end, time.min, IST))
    with database() as connection:
        events = connection.execute(
            """SELECT * FROM os_calendar_events WHERE user_id = ?
            AND julianday(starts_at) < julianday(?) AND julianday(ends_at) > julianday(?)
            ORDER BY starts_at, id""", (user_id, upper, lower),
        ).fetchall()
        tasks = connection.execute(
            """SELECT * FROM os_tasks WHERE user_id = ? AND scheduled_at IS NOT NULL
            AND julianday(scheduled_at) >= julianday(?) AND julianday(scheduled_at) < julianday(?)
            ORDER BY scheduled_at, id""", (user_id, lower, upper),
        ).fetchall()
    return {"start": start.isoformat(), "end": end.isoformat(),
            "events": [dict(row) for row in events], "tasks": [dict(row) for row in tasks]}


class ConflictCheck(UserRequest):
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    event_id: int | None = None
    task_id: int | None = None

    @model_validator(mode="after")
    def valid_range(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("End must be after start")
        return self


@router.post("/api/calendar/conflicts")
def calendar_conflicts(request: ConflictCheck):
    with database() as db:
        results = []
        for row in db.execute("SELECT * FROM os_calendar_events WHERE user_id = ?", (request.user_id,)):
            if row["id"] != request.event_id and datetime.fromisoformat(row["starts_at"]) < request.ends_at and datetime.fromisoformat(row["ends_at"]) > request.starts_at:
                results.append({"kind":"event", "title":row["title"]})
        for row in db.execute("SELECT * FROM os_tasks WHERE user_id = ? AND scheduled_at IS NOT NULL AND status != 'completed'", (request.user_id,)):
            start = datetime.fromisoformat(row["scheduled_at"])
            if row["id"] != request.task_id and start < request.ends_at and start + timedelta(minutes=row["minutes"]) > request.starts_at:
                results.append({"kind":"task", "title":row["title"]})
        return results


@router.post("/api/calendar/events", status_code=201)
def create_event(request: EventSave):
    with database() as connection:
        count = request.occurrences if request.recurrence != "none" else 1
        interval = timedelta(days=7 if request.recurrence == "weekly" else 1)
        first_id = None
        for index in range(count):
            offset = interval * index
            cursor = connection.execute(
                "INSERT INTO os_calendar_events (user_id, title, starts_at, ends_at, created_at) VALUES (?, ?, ?, ?, ?)",
                (request.user_id, request.title, utc_string(request.starts_at + offset),
                 utc_string(request.ends_at + offset), utc_now()),
            )
            if first_id is None:
                first_id = cursor.lastrowid
        return dict(connection.execute("SELECT * FROM os_calendar_events WHERE id = ?", (first_id,)).fetchone())


@router.put("/api/calendar/events/{event_id}")
def update_event(event_id: int, request: EventSave):
    with database() as connection:
        cursor = connection.execute(
            """UPDATE os_calendar_events SET title = ?, starts_at = ?, ends_at = ?
            WHERE id = ? AND user_id = ?""",
            (request.title, utc_string(request.starts_at), utc_string(request.ends_at), event_id, request.user_id),
        )
        if not cursor.rowcount:
            raise HTTPException(404, "Event not found")
        return dict(connection.execute("SELECT * FROM os_calendar_events WHERE id = ?", (event_id,)).fetchone())


@router.delete("/api/calendar/events/{event_id}")
def delete_event(event_id: int, user_id: UserId):
    with database() as connection:
        cursor = connection.execute("DELETE FROM os_calendar_events WHERE id = ? AND user_id = ?", (event_id, user_id))
        if not cursor.rowcount:
            raise HTTPException(404, "Event not found")
    return {"deleted": True}


@router.patch("/api/calendar/tasks/{task_id}")
def schedule_task(task_id: int, request: TaskSchedule):
    with database() as connection:
        cursor = connection.execute(
            "UPDATE os_tasks SET scheduled_at = ? WHERE id = ? AND user_id = ?",
            (utc_string(request.scheduled_at) if request.scheduled_at else None, task_id, request.user_id),
        )
        if not cursor.rowcount:
            raise HTTPException(404, "Task not found")
        return dict(connection.execute("SELECT * FROM os_tasks WHERE id = ?", (task_id,)).fetchone())


def habit_payload(connection, row, today: date):
    days = [item["day"] for item in connection.execute(
        "SELECT day FROM os_habit_checkins WHERE habit_id = ? ORDER BY day", (row["id"],),
    )]
    day_set = set(days)
    cursor = today if today.isoformat() in day_set else today - timedelta(days=1)
    streak = 0
    while cursor.isoformat() in day_set:
        streak += 1
        cursor -= timedelta(days=1)
    longest = run = 0
    previous = None
    for value in days:
        current = date.fromisoformat(value)
        run = run + 1 if previous and current == previous + timedelta(days=1) else 1
        longest = max(longest, run)
        previous = current
    created = datetime.fromisoformat(row["created_at"]).astimezone(IST).date()
    opportunities = max(1, (today - created).days + 1)
    return {**dict(row), "checked_today": today.isoformat() in day_set,
            "streak": streak, "longest_streak": longest, "completion_percent": round(len(days) * 100 / opportunities),
            "checkin_dates": days}


def local_today():
    return utc_datetime().astimezone(IST).date()


@router.get("/api/habits")
def list_habits(user_id: UserId):
    today = local_today()
    with database() as connection:
        rows = connection.execute("SELECT * FROM os_habits WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()
        return {"today": today.isoformat(), "habits": [habit_payload(connection, row, today) for row in rows]}


@router.post("/api/habits", status_code=201)
def create_habit(request: HabitSave):
    with database() as connection:
        cursor = connection.execute("INSERT INTO os_habits (user_id, title, created_at) VALUES (?, ?, ?)",
                                    (request.user_id, request.title, utc_now()))
        row = connection.execute("SELECT * FROM os_habits WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return habit_payload(connection, row, local_today())


@router.put("/api/habits/{habit_id}")
def edit_habit(habit_id: int, request: HabitSave):
    with database() as connection:
        cursor = connection.execute("UPDATE os_habits SET title = ? WHERE id = ? AND user_id = ?",
                                    (request.title, habit_id, request.user_id))
        if not cursor.rowcount:
            raise HTTPException(404, "Habit not found")
        row = connection.execute("SELECT * FROM os_habits WHERE id = ?", (habit_id,)).fetchone()
        return habit_payload(connection, row, local_today())


@router.put("/api/habits/{habit_id}/check-in")
def check_habit(habit_id: int, request: CheckIn):
    today = local_today()
    with database() as connection:
        row = require_row(connection.execute("SELECT * FROM os_habits WHERE id = ? AND user_id = ?",
                                             (habit_id, request.user_id)).fetchone(), "Habit")
        if request.checked:
            connection.execute("INSERT OR IGNORE INTO os_habit_checkins (habit_id, day) VALUES (?, ?)",
                               (habit_id, today.isoformat()))
        else:
            connection.execute("DELETE FROM os_habit_checkins WHERE habit_id = ? AND day = ?",
                               (habit_id, today.isoformat()))
        return habit_payload(connection, row, today)


@router.delete("/api/habits/{habit_id}")
def delete_habit(habit_id: int, user_id: UserId):
    with database() as connection:
        cursor = connection.execute("DELETE FROM os_habits WHERE id = ? AND user_id = ?", (habit_id, user_id))
        if not cursor.rowcount:
            raise HTTPException(404, "Habit not found")
    return {"deleted": True}
