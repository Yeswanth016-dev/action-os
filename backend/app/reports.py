"""Reports derived from recorded tasks, sessions, habits and goals."""
import csv
import io
import json
from datetime import datetime, time, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from .main import IST, UserRequest, database, elapsed_at, utc_datetime, utc_string
from .productivity import collection_payload
from .execution import task_row

router = APIRouter()
UserId = Annotated[str, Query(min_length=1, max_length=128)]
Category = Literal["Education", "Career", "Fitness", "Personal", "Learning", "Family", "Other"]


class CategorySave(UserRequest):
    category: Category | None = None


@router.get("/api/tasks/{task_id}/category")
def read_category(task_id: int, user_id: UserId):
    with database() as db:
        task_row(db, user_id, task_id)
        row = db.execute("SELECT category FROM os_task_categories WHERE task_id = ? AND user_id = ?", (task_id, user_id)).fetchone()
        return {"category": row["category"] if row else None}


@router.put("/api/tasks/{task_id}/category")
def category(task_id: int, request: CategorySave):
    with database() as db:
        task_row(db, request.user_id, task_id)
        if request.category:
            db.execute("""INSERT INTO os_task_categories VALUES (?, ?, ?) ON CONFLICT(task_id)
                DO UPDATE SET category = excluded.category""", (task_id, request.user_id, request.category))
        else:
            db.execute("DELETE FROM os_task_categories WHERE task_id = ? AND user_id = ?", (task_id, request.user_id))
    return {"category": request.category}


def review_data(user):
    now = utc_datetime()
    today = now.astimezone(IST).date()
    first = today - timedelta(days=today.weekday())
    last = first + timedelta(days=7)
    lower = datetime.combine(first, time.min, IST)
    upper = datetime.combine(last, time.min, IST)
    days = {(first + timedelta(days=i)).isoformat(): {"completed": 0, "focus_minutes": 0, "habit_checkins": 0}
            for i in range(7)}
    with database() as db:
        tasks = db.execute("SELECT * FROM os_tasks WHERE user_id = ?", (user,)).fetchall()
        sessions = db.execute("""SELECT s.*, c.category FROM os_focus_sessions s
            LEFT JOIN os_task_categories c ON c.task_id = s.task_id AND c.user_id = s.user_id
            WHERE s.user_id = ?""", (user,)).fetchall()
        habits = db.execute("SELECT id FROM os_habits WHERE user_id = ?", (user,)).fetchall()
        checkins = db.execute("""SELECT c.day FROM os_habit_checkins c JOIN os_habits h ON h.id = c.habit_id
            WHERE h.user_id = ? AND c.day >= ? AND c.day < ?""", (user, first.isoformat(), last.isoformat())).fetchall()
        collections = {}
        for kind, table in (("projects", "os_projects"), ("goals", "os_goals")):
            collections[kind] = [{"title": r["title"], "progress": collection_payload(db, kind, r)["progress"]}
                for r in db.execute(f"SELECT * FROM {table} WHERE user_id = ? AND status != 'archived'", (user,))]
    created = completed = overdue = count = 0
    focus_seconds = 0.0
    categories = {}
    for task in tasks:
        created += lower <= datetime.fromisoformat(task["created_at"]) < upper
        if task["completed_at"]:
            day = datetime.fromisoformat(task["completed_at"]).astimezone(IST).date().isoformat()
            if day in days:
                completed += 1
                days[day]["completed"] += 1
        overdue += bool(task["due_date"] and task["due_date"] < today.isoformat() and task["status"] != "completed")
    for session in sessions:
        start = datetime.fromisoformat(session["started_at"])
        if lower <= start < upper:
            count += 1
            seconds = elapsed_at(session, now)
            focus_seconds += seconds
            day = start.astimezone(IST).date().isoformat()
            days[day]["focus_minutes"] += seconds / 60
            cat = session["category"] or "Uncategorized"
            categories[cat] = categories.get(cat, 0) + seconds / 60
    for row in checkins:
        days[row["day"]]["habit_checkins"] += 1
    for day in days.values():
        day["focus_minutes"] = round(day["focus_minutes"], 2)
    return {"start": first.isoformat(), "end_exclusive": last.isoformat(), "timezone": "Asia/Kolkata",
            "created": created, "completed": completed, "currently_overdue": overdue,
            "focus_minutes": round(focus_seconds / 60, 2), "sessions": count,
            "average_focus_minutes": round(focus_seconds / count / 60, 2) if count else 0,
            "habit_checkins": len(checkins), "habit_opportunities": len(habits) * ((today - first).days + 1),
            "days": days, "categories": {k:round(v, 2) for k,v in categories.items()}, **collections,
            "achievements": [
                {"title":"First task completed", "earned":any(t["status"] == "completed" for t in tasks)},
                {"title":"First project completed", "earned":any(p["progress"] == 100 for p in collections["projects"])},
                {"title":"Focus hour this week", "earned":focus_seconds >= 3600},
                {"title":"Goal completed", "earned":any(g["progress"] == 100 for g in collections["goals"])},
            ]}


@router.get("/api/review")
def review(user_id: UserId):
    return review_data(user_id)


@router.get("/api/review.csv")
def export_review(user_id: UserId):
    report = review_data(user_id)
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(["IST date", "Completed tasks", "Focus minutes", "Habit check-ins"])
    for day, values in report["days"].items():
        writer.writerow([day, values["completed"], values["focus_minutes"], values["habit_checkins"]])
    return Response(stream.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="action-os-weekly-review.csv"'})


class ReviewNarrative(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    went_well: str = Field(min_length=1, max_length=2000)
    needs_attention: str = Field(min_length=1, max_length=2000)
    next_steps: list[str] = Field(min_length=1, max_length=8)


@router.post("/api/review/summary")
def summarize_review(request: UserRequest):
    from .ai_provider import SarvamProvider
    report = review_data(request.user_id)
    facts = {key:report[key] for key in ("start", "created", "completed", "currently_overdue", "focus_minutes",
             "average_focus_minutes", "habit_checkins", "habit_opportunities", "categories", "days")}
    return SarvamProvider().generate("Review these recorded metrics. Describe only what the numbers support. "
        "Do not infer causes for delays. Suggest practical next steps for next week.", json.dumps(facts), ReviewNarrative)
