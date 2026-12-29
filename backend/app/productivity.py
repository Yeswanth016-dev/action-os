"""Projects, goals, search and the workspace overview."""
import json
from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from .main import IST, UserRequest, database, utc_datetime, utc_now, utc_string
from .calendar_habits import habit_payload

router = APIRouter()
UserId = Annotated[str, Query(min_length=1, max_length=128)]
Kind = Literal["projects", "goals"]
Period = Literal["daily", "weekly", "monthly", "yearly", "academic", "professional", "personal", "fitness"]


class CollectionSave(UserRequest):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=10000)
    due_date: date | None = None
    priority: Literal["low", "medium", "high"] = "medium"
    status: Literal["active", "completed", "archived"] = "active"
    period: Period = "personal"


class MilestoneSave(UserRequest):
    title: str = Field(min_length=1, max_length=200)
    due_date: date | None = None
    completed: bool = False


class TaskCreate(UserRequest):
    title: str = Field(min_length=1, max_length=200)
    minutes: int = Field(ge=1, le=1440)
    priority: Literal["low", "medium", "high"] = "medium"
    due_date: date | None = None


def table_for(kind):
    return {"projects": "os_projects", "goals": "os_goals"}[kind]


def collection_row(connection, kind, parent_id, user_id):
    row = connection.execute(f"SELECT * FROM {table_for(kind)} WHERE id = ? AND user_id = ?",
                             (parent_id, user_id)).fetchone()
    if row is None:
        raise HTTPException(404, "Project or goal not found")
    return row


def collection_payload(connection, kind, row):
    args = (row["user_id"], kind, row["id"])
    milestones = [dict(item) for item in connection.execute(
        "SELECT * FROM os_milestones WHERE user_id = ? AND kind = ? AND parent_id = ? ORDER BY due_date, id", args)]
    tasks = [dict(item) for item in connection.execute(
        """SELECT t.* FROM os_collection_tasks l JOIN os_tasks t ON t.id = l.task_id
        WHERE l.user_id = ? AND l.kind = ? AND l.parent_id = ? AND t.user_id = l.user_id ORDER BY t.id""", args)]
    count = len(milestones) + len(tasks)
    done = sum(bool(item["completed"]) for item in milestones) + sum(t["status"] == "completed" for t in tasks)
    return {**dict(row), "milestones": milestones, "tasks": tasks,
            "progress": round(100 * done / count) if count else 0}


@router.get("/api/organize/{kind}")
def list_collections(kind: Kind, user_id: UserId):
    with database() as connection:
        rows = connection.execute(f"SELECT * FROM {table_for(kind)} WHERE user_id = ? ORDER BY updated_at DESC, id DESC",
                                  (user_id,)).fetchall()
        return [collection_payload(connection, kind, row) for row in rows]


@router.post("/api/organize/{kind}", status_code=201)
def create_collection(kind: Kind, request: CollectionSave):
    with database() as connection:
        now = utc_now()
        columns = "user_id, title, description, due_date, priority, status, created_at, updated_at"
        values = [request.user_id, request.title.strip(), request.description,
                  request.due_date.isoformat() if request.due_date else None,
                  request.priority, request.status, now, now]
        if not values[1]:
            raise HTTPException(422, "Title cannot be blank")
        if kind == "goals":
            columns += ", period"
            values.append(request.period)
        cursor = connection.execute(f"INSERT INTO {table_for(kind)} ({columns}) VALUES ({','.join('?' for _ in values)})", values)
        return collection_payload(connection, kind, collection_row(connection, kind, cursor.lastrowid, request.user_id))


@router.put("/api/organize/{kind}/{parent_id}")
def edit_collection(kind: Kind, parent_id: int, request: CollectionSave):
    with database() as connection:
        collection_row(connection, kind, parent_id, request.user_id)
        if not request.title.strip():
            raise HTTPException(422, "Title cannot be blank")
        fields = "title = ?, description = ?, due_date = ?, priority = ?, status = ?, updated_at = ?"
        values = [request.title.strip(), request.description, request.due_date.isoformat() if request.due_date else None,
                  request.priority, request.status, utc_now()]
        if kind == "goals":
            fields += ", period = ?"
            values.append(request.period)
        connection.execute(f"UPDATE {table_for(kind)} SET {fields} WHERE id = ? AND user_id = ?",
                           [*values, parent_id, request.user_id])
        return collection_payload(connection, kind, collection_row(connection, kind, parent_id, request.user_id))


@router.delete("/api/organize/{kind}/{parent_id}")
def delete_collection(kind: Kind, parent_id: int, user_id: UserId):
    with database() as connection:
        collection_row(connection, kind, parent_id, user_id)
        connection.execute("DELETE FROM os_collection_tasks WHERE user_id = ? AND kind = ? AND parent_id = ?", (user_id, kind, parent_id))
        connection.execute("DELETE FROM os_milestones WHERE user_id = ? AND kind = ? AND parent_id = ?", (user_id, kind, parent_id))
        connection.execute(f"DELETE FROM {table_for(kind)} WHERE id = ? AND user_id = ?", (parent_id, user_id))
    return {"deleted": True}


@router.post("/api/organize/{kind}/{parent_id}/milestones", status_code=201)
def create_milestone(kind: Kind, parent_id: int, request: MilestoneSave):
    with database() as connection:
        collection_row(connection, kind, parent_id, request.user_id)
        if not request.title.strip():
            raise HTTPException(422, "Title cannot be blank")
        connection.execute("""INSERT INTO os_milestones
            (user_id, kind, parent_id, title, due_date, completed, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (request.user_id, kind, parent_id, request.title.strip(),
             request.due_date.isoformat() if request.due_date else None, request.completed, utc_now()))
        return collection_payload(connection, kind, collection_row(connection, kind, parent_id, request.user_id))


@router.put("/api/organize/{kind}/{parent_id}/milestones/{milestone_id}")
def edit_milestone(kind: Kind, parent_id: int, milestone_id: int, request: MilestoneSave):
    with database() as connection:
        collection_row(connection, kind, parent_id, request.user_id)
        if not request.title.strip():
            raise HTTPException(422, "Title cannot be blank")
        cursor = connection.execute("""UPDATE os_milestones SET title = ?, due_date = ?, completed = ?
            WHERE id = ? AND user_id = ? AND kind = ? AND parent_id = ?""",
            (request.title.strip(), request.due_date.isoformat() if request.due_date else None,
             request.completed, milestone_id, request.user_id, kind, parent_id))
        if not cursor.rowcount:
            raise HTTPException(404, "Milestone not found")
        return collection_payload(connection, kind, collection_row(connection, kind, parent_id, request.user_id))


@router.delete("/api/organize/{kind}/{parent_id}/milestones/{milestone_id}")
def delete_milestone(kind: Kind, parent_id: int, milestone_id: int, user_id: UserId):
    with database() as connection:
        cursor = connection.execute("""DELETE FROM os_milestones WHERE id = ? AND user_id = ?
            AND kind = ? AND parent_id = ?""", (milestone_id, user_id, kind, parent_id))
        if not cursor.rowcount:
            raise HTTPException(404, "Milestone not found")
    return {"deleted": True}


@router.put("/api/organize/{kind}/{parent_id}/tasks/{task_id}")
def link_task(kind: Kind, parent_id: int, task_id: int, request: UserRequest):
    with database() as connection:
        collection_row(connection, kind, parent_id, request.user_id)
        if not connection.execute("SELECT id FROM os_tasks WHERE id = ? AND user_id = ?", (task_id, request.user_id)).fetchone():
            raise HTTPException(404, "Task not found")
        connection.execute("INSERT OR IGNORE INTO os_collection_tasks VALUES (?, ?, ?, ?)",
                           (request.user_id, kind, parent_id, task_id))
        return collection_payload(connection, kind, collection_row(connection, kind, parent_id, request.user_id))


@router.delete("/api/organize/{kind}/{parent_id}/tasks/{task_id}")
def unlink_task(kind: Kind, parent_id: int, task_id: int, user_id: UserId):
    with database() as connection:
        collection_row(connection, kind, parent_id, user_id)
        connection.execute("DELETE FROM os_collection_tasks WHERE user_id = ? AND kind = ? AND parent_id = ? AND task_id = ?",
                           (user_id, kind, parent_id, task_id))
    return {"deleted": True}


@router.post("/api/tasks", status_code=201)
def create_task(request: TaskCreate):
    title = request.title.strip()
    if not title:
        raise HTTPException(422, "Title cannot be blank")
    with database() as connection:
        now = utc_now()
        task = {"title": title, "minutes": request.minutes, "priority": request.priority}
        plan = connection.execute("""INSERT INTO os_plans
            (user_id, status, created_at, available_minutes, tasks_json) VALUES (?, 'approved', ?, ?, ?)""",
            (request.user_id, now, request.minutes, json.dumps([task], ensure_ascii=False)))
        cursor = connection.execute("""INSERT INTO os_tasks
            (user_id, plan_id, title, minutes, priority, status, created_at, due_date)
            VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)""",
            (request.user_id, plan.lastrowid, title, request.minutes, request.priority, now,
             request.due_date.isoformat() if request.due_date else None))
        return dict(connection.execute("SELECT * FROM os_tasks WHERE id = ?", (cursor.lastrowid,)).fetchone())


@router.get("/api/search")
def search(user_id: UserId, q: str = Query(min_length=1, max_length=100)):
    needle = q.strip().casefold()
    if not needle:
        return []
    sources = [("task", "os_tasks", "My Tasks"), ("project", "os_projects", "Projects & Goals"),
               ("goal", "os_goals", "Projects & Goals"), ("note", "os_notes", "My Workspace"),
               ("event", "os_calendar_events", "Calendar"), ("habit", "os_habits", "Habits")]
    results = []
    with database() as connection:
        for kind, table, page in sources:
            for row in connection.execute(f"SELECT * FROM {table} WHERE user_id = ? ORDER BY id DESC", (user_id,)):
                if needle in row["title"].casefold():
                    item = {"kind": kind, "id": row["id"], "title": row["title"], "page": page}
                    if kind == "event":
                        item["date"] = datetime.fromisoformat(row["starts_at"]).astimezone(IST).date().isoformat()
                    results.append(item)
                    if len(results) >= 50:
                        return results
    return results


@router.get("/api/overview")
def overview(user_id: UserId):
    now = utc_datetime()
    today = now.astimezone(IST).date()
    start = utc_string(datetime.combine(today, time.min, IST))
    end = utc_string(datetime.combine(today + timedelta(days=1), time.min, IST))
    with database() as connection:
        tasks = [dict(row) for row in connection.execute("SELECT * FROM os_tasks WHERE user_id = ? ORDER BY id", (user_id,))]
        events = [dict(row) for row in connection.execute("""SELECT * FROM os_calendar_events WHERE user_id = ?
            AND julianday(starts_at) < julianday(?) AND julianday(ends_at) > julianday(?) ORDER BY starts_at""",
            (user_id, end, start))]
        habits = [habit_payload(connection, row, today) for row in connection.execute(
            "SELECT * FROM os_habits WHERE user_id = ? ORDER BY id", (user_id,))]
        goals = [collection_payload(connection, "goals", row) for row in connection.execute(
            "SELECT * FROM os_goals WHERE user_id = ? AND status != 'archived'", (user_id,))]
    open_tasks = [t for t in tasks if t["status"] in ("pending", "in_progress", "partly_done")]
    due = today.isoformat()
    overdue = [t for t in open_tasks if t["due_date"] and t["due_date"] < due]
    completed_today = [t for t in tasks if t["completed_at"] and
                       datetime.fromisoformat(t["completed_at"]).astimezone(IST).date() == today]
    schedule = [{"kind": "event", "title": e["title"], "at": e["starts_at"],
                 "minutes": round((datetime.fromisoformat(e["ends_at"]) - datetime.fromisoformat(e["starts_at"])).total_seconds() / 60)}
                for e in events]
    schedule += [{"kind": "task", "title": t["title"], "at": t["scheduled_at"],
                  "minutes": t["minutes"], "priority": t["priority"], "status": t["status"]}
                 for t in tasks if t["scheduled_at"] and
                 datetime.fromisoformat(t["scheduled_at"]).astimezone(IST).date() == today]
    schedule.sort(key=lambda item: item["at"])
    priorities = sorted(open_tasks, key=lambda t: (t["due_date"] or "9999", {"high": 0, "medium": 1, "low": 2}[t["priority"]], t["id"]))
    return {"date": due, "completed_today": len(completed_today), "pending": len(open_tasks),
            "overdue": len(overdue), "schedule": schedule, "priorities": priorities[:5],
            "habit_streak": max((h["streak"] for h in habits), default=0),
            "habits_checked": sum(h["checked_today"] for h in habits), "habit_count": len(habits),
            "goals": goals}


class DailyBriefing(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    summary: str = Field(min_length=1, max_length=2000)
    next_action: str = Field(min_length=1, max_length=500)


@router.post("/api/overview/briefing")
def ai_briefing(request: UserRequest):
    from .ai_provider import SarvamProvider
    from .main import get_preferences, progress
    overview_data = overview(request.user_id)
    prefs = get_preferences(request.user_id)
    activity = progress(request.user_id)
    facts = {
        "date":overview_data["date"], "open":overview_data["pending"],
        "overdue":overview_data["overdue"], "completed_today":overview_data["completed_today"],
        "priorities":[{k:t[k] for k in ("title", "priority", "due_date")} for t in overview_data["priorities"]],
        "schedule":overview_data["schedule"], "focus_minutes_today":activity["week"][-1]["focus_minutes"],
        "daily_available_minutes":prefs["daily_available_minutes"],
    }
    return SarvamProvider().generate("Summarize today's priorities and suggest a next action using only these facts. "
        "Do not claim to have changed anything. If availability is null, say it is unknown.",
        json.dumps(facts, ensure_ascii=False), DailyBriefing)
