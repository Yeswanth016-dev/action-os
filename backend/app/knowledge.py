"""Reviewed note assistance using the configured planning provider."""
import json

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .ai_provider import SarvamProvider
from .main import ProposedTask, UserRequest, database, utc_now

router = APIRouter()


class NoteSuggestions(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    summary: str = Field(min_length=1, max_length=4000)
    actions: list[ProposedTask] = Field(max_length=30)


class ReviewedActions(UserRequest):
    tasks: list[ProposedTask] = Field(min_length=1, max_length=30)


@router.post("/api/workspace/notes/{note_id}/suggest")
def suggest_note(note_id: int, request: UserRequest):
    with database() as db:
        note = db.execute("SELECT title, content FROM os_notes WHERE id = ? AND user_id = ?",
                          (note_id, request.user_id)).fetchone()
    if not note:
        raise HTTPException(404, "Note not found")
    return SarvamProvider().generate("Summarize the note and suggest actionable tasks.",
                                     note["title"] + "\n" + note["content"], NoteSuggestions)


@router.post("/api/workspace/notes/{note_id}/propose", status_code=201)
def propose_actions(note_id: int, request: ReviewedActions):
    titles = [t.title.strip().casefold() for t in request.tasks]
    if any(not t for t in titles) or len(set(titles)) != len(titles):
        raise HTTPException(422, "Task titles must be nonempty and unique")
    with database() as db:
        if not db.execute("SELECT id FROM os_notes WHERE id = ? AND user_id = ?", (note_id, request.user_id)).fetchone():
            raise HTTPException(404, "Note not found")
        now = utc_now()
        tasks = [t.model_dump() for t in request.tasks]
        cursor = db.execute("""INSERT INTO os_plans (user_id, status, created_at, available_minutes, tasks_json)
            VALUES (?, 'proposed', ?, NULL, ?)""", (request.user_id, now, json.dumps(tasks, ensure_ascii=False)))
        return {"plan_id": cursor.lastrowid, "tasks": tasks}


class GoalBreakdown(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    milestones: list[str] = Field(min_length=1, max_length=15)
    tasks: list[ProposedTask] = Field(min_length=1, max_length=30)
    resources: list[str] = Field(max_length=10)
    completion_criteria: list[str] = Field(min_length=1, max_length=15)


class ReviewedGoal(UserRequest):
    milestones: list[str] = Field(min_length=1, max_length=15)
    tasks: list[ProposedTask] = Field(min_length=1, max_length=30)


@router.post("/api/organize/goals/{goal_id}/suggest")
def suggest_goal(goal_id: int, request: UserRequest):
    from .productivity import collection_row
    with database() as db:
        goal = collection_row(db, "goals", goal_id, request.user_id)
        text = json.dumps({k: goal[k] for k in ("title", "description", "period", "due_date")})
    return SarvamProvider().generate("Break this goal into learning milestones, weekly activities and daily tasks. "
        "Include suggested resources and observable completion criteria. Do not claim to have saved anything.",
        text, GoalBreakdown)


@router.post("/api/organize/goals/{goal_id}/apply")
def apply_goal(goal_id: int, request: ReviewedGoal):
    from .productivity import collection_row, collection_payload
    if any(not m.strip() or len(m) > 200 for m in request.milestones):
        raise HTTPException(422, "Milestones must contain 1 to 200 characters")
    titles = [t.title.strip().casefold() for t in request.tasks]
    if any(not t for t in titles) or len(set(titles)) != len(titles):
        raise HTTPException(422, "Task titles must be nonempty and unique")
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        goal = collection_row(db, "goals", goal_id, request.user_id)
        now = utc_now()
        tasks = [t.model_dump() for t in request.tasks]
        plan = db.execute("""INSERT INTO os_plans (user_id, status, created_at, available_minutes, tasks_json)
            VALUES (?, 'approved', ?, NULL, ?)""", (request.user_id, now, json.dumps(tasks, ensure_ascii=False)))
        for title in request.milestones:
            db.execute("""INSERT INTO os_milestones (user_id, kind, parent_id, title, completed, created_at)
                VALUES (?, 'goals', ?, ?, 0, ?)""", (request.user_id, goal_id, title.strip(), now))
        for task in tasks:
            cursor = db.execute("""INSERT INTO os_tasks (user_id, plan_id, title, minutes, priority, status, created_at)
                VALUES (?, ?, ?, ?, ?, 'pending', ?)""",
                (request.user_id, plan.lastrowid, task["title"].strip(), task["minutes"], task["priority"], now))
            db.execute("INSERT INTO os_collection_tasks VALUES (?, 'goals', ?, ?)", (request.user_id, goal_id, cursor.lastrowid))
        return collection_payload(db, "goals", goal)
