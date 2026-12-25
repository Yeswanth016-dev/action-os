"""ACTION OS planning API."""
import json
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
app = FastAPI(title="ACTION OS", version="0.1.0")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def database_path() -> Path:
    url = os.getenv("DATABASE_URL", "sqlite:///./action_os.db")
    if not url.startswith("sqlite:///"):
        raise ValueError("DATABASE_URL must use sqlite:///")
    path = Path(url.removeprefix("sqlite:///"))
    return path if path.is_absolute() else ROOT / path


@contextmanager
def database():
    connection = sqlite3.connect(database_path(), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS os_plans (
                id INTEGER PRIMARY KEY,
                user_id TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                available_minutes INTEGER,
                tasks_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS os_tasks (
                id INTEGER PRIMARY KEY,
                user_id TEXT NOT NULL,
                plan_id INTEGER NOT NULL REFERENCES os_plans(id),
                title TEXT NOT NULL,
                minutes INTEGER NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
        """)
        if "available_minutes" not in {
            row["name"] for row in connection.execute("PRAGMA table_info(os_plans)")
        }:
            connection.execute("BEGIN IMMEDIATE")
            if "available_minutes" not in {
                row["name"] for row in connection.execute("PRAGMA table_info(os_plans)")
            }:
                connection.execute("ALTER TABLE os_plans ADD COLUMN available_minutes INTEGER")
            connection.commit()
        with connection:
            yield connection
    finally:
        connection.close()


class UserRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=128)


class ChatRequest(UserRequest):
    message: str = Field(min_length=1, max_length=8000)


class ProposedTask(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    title: str = Field(min_length=1, max_length=200)
    minutes: int = Field(gt=0, le=1440)
    priority: Literal["low", "medium", "high"]


class ModelPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    reply: str = Field(min_length=1, max_length=4000)
    available_minutes: int | None = Field(ge=1)
    tasks: list[ProposedTask] = Field(max_length=30)


class TimeLimitExceeded(ValueError):
    def __init__(self, total: int, limit: int):
        self.total = total
        self.limit = limit
        super().__init__(f"Task total {total} exceeds available time {limit}")


def parse_plan(content: str | None, finish_reason: str | None) -> ModelPlan:
    if finish_reason == "length":
        raise ValueError("Model output exceeded the token budget")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Empty model content")
    raw = content.strip()
    if raw.startswith("```"):
        fence = re.fullmatch(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```", raw, re.DOTALL | re.IGNORECASE)
        if not fence:
            raise ValueError("Incomplete or invalid JSON code fence")
        raw = fence.group(1)
    plan = ModelPlan.model_validate_json(raw)
    titles = [task.title.strip().casefold() for task in plan.tasks]
    if any(not title for title in titles) or len(set(titles)) != len(titles):
        raise ValueError("Empty or duplicate task titles")
    total = sum(task.minutes for task in plan.tasks)
    if plan.available_minutes is not None and total > plan.available_minutes:
        raise TimeLimitExceeded(total, plan.available_minutes)
    return plan


def generate_plan(message: str) -> ModelPlan:
    key = os.getenv("SARVAM_API_KEY")
    if not key:
        raise HTTPException(503, "Planning service unavailable")
    from sarvamai import SarvamAI

    client = SarvamAI(api_subscription_key=key)
    schema = ModelPlan.model_json_schema()
    messages = [
        {
            "role": "system",
            "content": (
                "Plan everyday goals. Return a JSON object matching the supplied schema. "
                "Set available_minutes to the user's stated time budget in minutes, "
                "or null if the user did not give a time budget. The sum of all task "
                "minutes, including breaks, must not exceed that budget. Include breaks "
                "when useful. If essential information "
                "is missing, ask a question in reply and return an empty tasks array. "
                "Never claim tasks have been saved. Reply in the user's language. "
                "Schema: " + json.dumps(schema, ensure_ascii=False)
            ),
        },
        {"role": "user", "content": message},
    ]
    for attempt in range(2):
        try:
            result = client.chat.completions_v2(
                model="sarvam-105b",
                messages=messages,
                reasoning_effort="none",
                max_tokens=4096,
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": "action_plan", "strict": True, "schema": schema},
                },
            )
        except Exception:
            raise HTTPException(503, "Planning service unavailable") from None
        try:
            choice = result.choices[0]
            return parse_plan(choice.message.content, choice.finish_reason)
        except TimeLimitExceeded as exc:
            if attempt == 1:
                raise HTTPException(502, {
                    "message": "Plan exceeds available time",
                    "total_minutes": exc.total,
                    "available_minutes": exc.limit,
                }) from None
            messages = messages + [{
                "role": "user",
                "content": (
                    f"The previous plan totaled {exc.total} minutes including breaks, "
                    f"but the limit is {exc.limit} minutes. Return a complete plan "
                    "within that limit using the same schema."
                ),
            }]
        except (AttributeError, IndexError, TypeError, ValueError, ValidationError):
            if attempt == 0:
                messages = messages + [{
                    "role": "user",
                    "content": "The previous response was invalid. Return only a complete JSON object matching the schema.",
                }]
    raise HTTPException(502, "Invalid planning response")


@app.get("/api/health")
def health():
    with database() as connection:
        connection.execute("SELECT 1").fetchone()
    return {"status": "ok"}


@app.post("/api/chat")
def chat(request: ChatRequest):
    proposal = generate_plan(request.message)
    if not proposal.tasks:
        return {"reply": proposal.reply, "plan_id": None, "plan": None}
    tasks = [task.model_dump() for task in proposal.tasks]
    created = utc_now()
    with database() as connection:
        cursor = connection.execute(
            """INSERT INTO os_plans
            (user_id, status, created_at, available_minutes, tasks_json) VALUES (?, ?, ?, ?, ?)""",
            (request.user_id, "proposed", created, proposal.available_minutes,
             json.dumps(tasks, ensure_ascii=False)),
        )
        plan_id = cursor.lastrowid
    return {
        "reply": proposal.reply,
        "plan_id": plan_id,
        "plan": {
            "id": plan_id, "user_id": request.user_id, "status": "proposed",
            "created_at": created, "available_minutes": proposal.available_minutes, "tasks": tasks,
        },
    }


@app.post("/api/plans/{plan_id}/approve")
def approve(plan_id: int, request: UserRequest):
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        plan = connection.execute(
            "SELECT * FROM os_plans WHERE id = ? AND user_id = ?",
            (plan_id, request.user_id),
        ).fetchone()
        if plan is None:
            raise HTTPException(404, "Plan not found")
        if plan["status"] == "proposed":
            created = utc_now()
            for task in json.loads(plan["tasks_json"]):
                connection.execute(
                    """INSERT INTO os_tasks
                    (user_id, plan_id, title, minutes, priority, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (request.user_id, plan_id, task["title"], task["minutes"],
                     task["priority"], "pending", created),
                )
            connection.execute("UPDATE os_plans SET status = 'approved' WHERE id = ?", (plan_id,))
        rows = connection.execute(
            "SELECT * FROM os_tasks WHERE plan_id = ? AND user_id = ? ORDER BY id",
            (plan_id, request.user_id),
        ).fetchall()
        return {"plan_id": plan_id, "status": "approved", "tasks": [dict(row) for row in rows]}


@app.get("/api/tasks")
def list_tasks(user_id: str = Query(min_length=1, max_length=128)):
    with database() as connection:
        rows = connection.execute(
            "SELECT * FROM os_tasks WHERE user_id = ? ORDER BY id", (user_id,)
        ).fetchall()
        return [dict(row) for row in rows]
