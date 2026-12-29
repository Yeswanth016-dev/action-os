"""Focus annotations and reusable routines."""
import json
from datetime import time
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from .main import UserRequest, database, elapsed_at, focus_row, utc_datetime, utc_now, utc_string

router = APIRouter()
UserId = Annotated[str, Query(min_length=1, max_length=128)]


class FocusDetails(UserRequest):
    notes: str = Field(default="", max_length=10000)
    distractions: int = Field(default=0, ge=0, le=10000)


class RoutineSave(UserRequest):
    title: str = Field(min_length=1, max_length=200)
    category: Literal["morning", "evening", "study", "fitness", "custom"] = "custom"
    steps: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(min_length=1, max_length=50)
    time_of_day: time | None = None
    reminder: bool = False


def routine_row(db, user, rid):
    row = db.execute("SELECT * FROM os_routines WHERE user_id = ? AND id = ?", (user, rid)).fetchone()
    if not row:
        raise HTTPException(404, "Routine not found")
    return row


def routine_payload(row):
    result = dict(row)
    result["steps"] = json.loads(result.pop("steps_json"))
    result["reminder"] = bool(result["reminder"])
    return result


@router.get("/api/routines")
def routines(user_id: UserId):
    with database() as db:
        return [routine_payload(row) for row in db.execute(
            "SELECT * FROM os_routines WHERE user_id = ? ORDER BY title", (user_id,))]


def routine_values(request):
    if not request.title.strip() or any(not step.strip() for step in request.steps):
        raise HTTPException(422, "Title and steps cannot be blank")
    if request.reminder and request.time_of_day is None:
        raise HTTPException(422, "Choose a time for the reminder")
    return (request.title.strip(), request.category, json.dumps([s.strip() for s in request.steps]),
            request.time_of_day.isoformat(timespec="minutes") if request.time_of_day else None, request.reminder)


@router.post("/api/routines", status_code=201)
def create_routine(request: RoutineSave):
    values = routine_values(request)
    with database() as db:
        now = utc_now()
        cursor = db.execute("""INSERT INTO os_routines
            (user_id, title, category, steps_json, time_of_day, reminder, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", (request.user_id, *values, now, now))
        return routine_payload(routine_row(db, request.user_id, cursor.lastrowid))


@router.put("/api/routines/{routine_id}")
def update_routine(routine_id: int, request: RoutineSave):
    values = routine_values(request)
    with database() as db:
        routine_row(db, request.user_id, routine_id)
        db.execute("""UPDATE os_routines SET title = ?, category = ?, steps_json = ?, time_of_day = ?,
            reminder = ?, updated_at = ? WHERE id = ? AND user_id = ?""", (*values, utc_now(), routine_id, request.user_id))
        return routine_payload(routine_row(db, request.user_id, routine_id))


@router.delete("/api/routines/{routine_id}")
def delete_routine(routine_id: int, user_id: UserId):
    with database() as db:
        routine_row(db, user_id, routine_id)
        db.execute("DELETE FROM os_routines WHERE id = ? AND user_id = ?", (routine_id, user_id))
    return {"deleted": True}


@router.get("/api/focus/history")
def history(user_id: UserId):
    with database() as db:
        rows = db.execute("""SELECT s.*, t.title AS task_title, COALESCE(d.notes, '') AS notes,
            COALESCE(d.distractions, 0) AS distractions FROM os_focus_sessions s
            JOIN os_tasks t ON t.id = s.task_id AND t.user_id = s.user_id
            LEFT JOIN os_focus_details d ON d.session_id = s.id AND d.user_id = s.user_id
            WHERE s.user_id = ? ORDER BY s.started_at DESC, s.id DESC""", (user_id,)).fetchall()
        now = utc_datetime()
        return [{**dict(row), "elapsed_seconds": int(elapsed_at(row, now))} for row in rows]


@router.put("/api/focus/{session_id}/details")
def save_details(session_id: int, request: FocusDetails):
    with database() as db:
        focus_row(db, session_id, request.user_id)
        db.execute("""INSERT INTO os_focus_details VALUES (?, ?, ?, ?, ?) ON CONFLICT(session_id)
            DO UPDATE SET notes = excluded.notes, distractions = excluded.distractions, updated_at = excluded.updated_at""",
            (session_id, request.user_id, request.notes, request.distractions, utc_now()))
    return {"notes": request.notes, "distractions": request.distractions}


@router.get("/api/focus/{session_id}/details")
def read_details(session_id: int, user_id: UserId):
    with database() as db:
        focus_row(db, session_id, user_id)
        row = db.execute("SELECT notes, distractions FROM os_focus_details WHERE session_id = ? AND user_id = ?",
                         (session_id, user_id)).fetchone()
        return dict(row) if row else {"notes": "", "distractions": 0}


@router.post("/api/focus/{session_id}/cancel")
def cancel_focus(session_id: int, request: UserRequest):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = focus_row(db, session_id, request.user_id)
        if row["state"] not in ("active", "paused"):
            raise HTTPException(409, "Only a running or paused session can be cancelled")
        now = utc_datetime()
        db.execute("""UPDATE os_focus_sessions SET state = 'cancelled', elapsed_seconds = ?,
            running_since = NULL, ended_at = ? WHERE id = ?""", (elapsed_at(row, now), utc_string(now), session_id))
        db.execute("UPDATE os_tasks SET status = 'pending' WHERE id = ? AND user_id = ?", (row["task_id"], request.user_id))
    return {"cancelled": True}


class RoutineIdea(UserRequest):
    goal: str = Field(min_length=1, max_length=1000)


class RoutineSuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title: str = Field(min_length=1, max_length=200)
    category: Literal["morning", "evening", "study", "fitness", "custom"]
    steps: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(min_length=1, max_length=50)
    time_of_day: str | None
    reminder: bool


@router.post("/api/routines/suggest")
def suggest_routine(request: RoutineIdea):
    from .ai_provider import SarvamProvider
    from .main import get_preferences
    preferences = get_preferences(request.user_id)
    return SarvamProvider().generate("Suggest a practical routine for this goal. Return a draft only. "
        "Use the user's focus duration and availability when relevant.",
        json.dumps({"goal":request.goal, "preferences":preferences}), RoutineSuggestion)
