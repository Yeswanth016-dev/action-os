"""ACTION OS planning API."""
import json
import logging
import math
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
app = FastAPI(title="ACTION OS", version="0.1.0")
IST = timezone(timedelta(hours=5, minutes=30), "IST")
plan_log = logging.getLogger("uvicorn.error")


def utc_datetime() -> datetime:
    return datetime.now(timezone.utc)


def utc_string(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def utc_now() -> str:
    return utc_string(utc_datetime())


def database_path() -> Path:
    url = os.getenv("DATABASE_URL", "sqlite:///./action_os.db")
    if not url.startswith("sqlite:///"):
        raise ValueError("DATABASE_URL must use sqlite:///")
    path = Path(url.removeprefix("sqlite:///"))
    return path if path.is_absolute() else ROOT / path


@contextmanager
def database():
    url = configured_database_url()
    if os.getenv("VERCEL") and not url.startswith(("postgres://", "postgresql://")):
        raise RuntimeError("Set DATABASE_URL or POSTGRES_URL to a PostgreSQL URL on Vercel")
    if url.startswith(("postgres://", "postgresql://")):
        from .postgres import PostgresConnection
        connection = PostgresConnection(url)
    else:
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
                created_at TEXT NOT NULL,
                scheduled_at TEXT
            );
            CREATE TABLE IF NOT EXISTS os_focus_sessions (
                id INTEGER PRIMARY KEY,
                user_id TEXT NOT NULL,
                task_id INTEGER NOT NULL REFERENCES os_tasks(id),
                planned_minutes INTEGER NOT NULL,
                state TEXT NOT NULL,
                started_at TEXT NOT NULL,
                running_since TEXT,
                elapsed_seconds REAL NOT NULL DEFAULT 0,
                ended_at TEXT
            );
            CREATE TABLE IF NOT EXISTS os_automations (
                id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, title TEXT NOT NULL, trigger_type TEXT NOT NULL,
                enabled INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS os_automation_runs (
                id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, rule_id INTEGER NOT NULL REFERENCES os_automations(id) ON DELETE CASCADE,
                source_key TEXT NOT NULL, outcome TEXT NOT NULL, created_at TEXT NOT NULL,
                UNIQUE(rule_id, source_key)
            );
            CREATE TABLE IF NOT EXISTS os_task_categories (
                task_id INTEGER PRIMARY KEY REFERENCES os_tasks(id) ON DELETE CASCADE,
                user_id TEXT NOT NULL, category TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS os_focus_details (
                session_id INTEGER PRIMARY KEY REFERENCES os_focus_sessions(id) ON DELETE CASCADE,
                user_id TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '', distractions INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS os_routines (
                id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, title TEXT NOT NULL, category TEXT NOT NULL,
                steps_json TEXT NOT NULL, time_of_day TEXT, reminder INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS os_task_dependencies (
                user_id TEXT NOT NULL, task_id INTEGER NOT NULL REFERENCES os_tasks(id) ON DELETE CASCADE,
                depends_on INTEGER NOT NULL REFERENCES os_tasks(id) ON DELETE CASCADE,
                PRIMARY KEY (user_id, task_id, depends_on)
            );
            CREATE TABLE IF NOT EXISTS os_notifications (
                id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, source_key TEXT NOT NULL,
                category TEXT NOT NULL, title TEXT NOT NULL, created_at TEXT NOT NULL,
                read_at TEXT, snoozed_until TEXT, UNIQUE(user_id, source_key)
            );
            CREATE TABLE IF NOT EXISTS os_notification_settings (
                user_id TEXT PRIMARY KEY, enabled INTEGER NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS os_projects (
                id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, title TEXT NOT NULL,
                description TEXT NOT NULL, due_date TEXT, priority TEXT NOT NULL,
                status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS os_goals (
                id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, title TEXT NOT NULL,
                description TEXT NOT NULL, due_date TEXT, priority TEXT NOT NULL,
                status TEXT NOT NULL, period TEXT NOT NULL,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS os_milestones (
                id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, kind TEXT NOT NULL,
                parent_id INTEGER NOT NULL, title TEXT NOT NULL, due_date TEXT,
                completed INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS os_collection_tasks (
                user_id TEXT NOT NULL, kind TEXT NOT NULL, parent_id INTEGER NOT NULL,
                task_id INTEGER NOT NULL REFERENCES os_tasks(id) ON DELETE CASCADE,
                PRIMARY KEY (user_id, kind, parent_id, task_id)
            );
            CREATE TABLE IF NOT EXISTS os_note_folders (
                id INTEGER PRIMARY KEY,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS os_notes (
                id INTEGER PRIMARY KEY,
                user_id TEXT NOT NULL,
                folder_id INTEGER REFERENCES os_note_folders(id) ON DELETE SET NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                pinned INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS notes_by_user ON os_notes(user_id, updated_at);
            CREATE TABLE IF NOT EXISTS os_calendar_events (
                id INTEGER PRIMARY KEY,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                starts_at TEXT NOT NULL,
                ends_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS calendar_events_by_user
            ON os_calendar_events(user_id, starts_at);
            CREATE TABLE IF NOT EXISTS os_habits (
                id INTEGER PRIMARY KEY,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS os_habit_checkins (
                habit_id INTEGER NOT NULL REFERENCES os_habits(id) ON DELETE CASCADE,
                day TEXT NOT NULL,
                PRIMARY KEY (habit_id, day)
            );
            CREATE TABLE IF NOT EXISTS os_preferences (
                user_id TEXT PRIMARY KEY,
                preferred_language TEXT,
                focus_minutes INTEGER,
                daily_available_minutes INTEGER,
                updated_at TEXT NOT NULL
            );
            CREATE UNIQUE INDEX IF NOT EXISTS one_open_focus_per_user
            ON os_focus_sessions(user_id)
            WHERE state IN ('active', 'paused', 'awaiting_confirmation');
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
        if "scheduled_at" not in {
            row["name"] for row in connection.execute("PRAGMA table_info(os_tasks)")
        }:
            connection.execute("BEGIN IMMEDIATE")
            if "scheduled_at" not in {
                row["name"] for row in connection.execute("PRAGMA table_info(os_tasks)")
            }:
                connection.execute("ALTER TABLE os_tasks ADD COLUMN scheduled_at TEXT")
            connection.commit()
        if not {"completed_at", "due_date"}.issubset({row["name"] for row in connection.execute("PRAGMA table_info(os_tasks)")}):
            connection.execute("BEGIN IMMEDIATE")
            task_columns = {row["name"] for row in connection.execute("PRAGMA table_info(os_tasks)")}
            for column in ("completed_at", "due_date"):
                if column not in task_columns:
                    connection.execute(f"ALTER TABLE os_tasks ADD COLUMN {column} TEXT")
            connection.commit()
        if not {"archived", "tags_json"}.issubset({row["name"] for row in connection.execute("PRAGMA table_info(os_notes)")}):
            connection.execute("BEGIN IMMEDIATE")
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(os_notes)")}
            if "archived" not in columns:
                connection.execute("ALTER TABLE os_notes ADD COLUMN archived INTEGER NOT NULL DEFAULT 0")
            if "tags_json" not in columns:
                connection.execute("ALTER TABLE os_notes ADD COLUMN tags_json TEXT NOT NULL DEFAULT '[]'")
            connection.commit()
        with connection:
            yield connection
    finally:
        connection.close()


def configured_database_url() -> str:
    database_url = os.getenv("DATABASE_URL")
    postgres_url = os.getenv("POSTGRES_URL")
    if os.getenv("VERCEL"):
        for candidate in (postgres_url, database_url):
            if candidate and candidate.startswith(("postgres://", "postgresql://")):
                return psycopg_compatible_url(candidate)
    return database_url or postgres_url or "sqlite:///./action_os.db"


def psycopg_compatible_url(url: str) -> str:
    """Remove Supabase Marketplace metadata psycopg does not recognize."""
    parts = urlsplit(url)
    query = urlencode([
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key != "supa"
    ])
    return urlunsplit(parts._replace(query=query))


class UserRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=128)


class ChatTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(UserRequest):
    message: str = Field(min_length=1, max_length=8000)
    response_language: Literal["en-IN", "te-IN"] | None = None
    history: list[ChatTurn] = Field(default_factory=list, max_length=12)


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


class DuplicateTaskTitle(ValueError):
    def __init__(self, title: str, first: int, repeated: int):
        self.title = title
        super().__init__(f"Duplicate task title {title!r} at positions {first} and {repeated}")


class TimeLimitExceeded(ValueError):
    def __init__(self, total: int, limit: int):
        self.total = total
        self.limit = limit
        super().__init__(f"Task total {total} exceeds available time {limit}")


def parse_plan(content: str | None, finish_reason: str | None, label_repeated_breaks: bool = False) -> ModelPlan:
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
    if label_repeated_breaks:
        reserved = {task.title.strip().casefold() for task in plan.tasks}
        seen = set()
        for task in plan.tasks:
            title = task.title.strip()
            normalized = title.casefold()
            if normalized in seen and re.search(r"\bbreak\b|విరామ", title, re.I):
                number = 2
                while True:
                    suffix = f" ({number})"
                    label = title[:200 - len(suffix)].rstrip() + suffix
                    if label.casefold() not in reserved:
                        break
                    number += 1
                task.title = label
                reserved.add(label.casefold())
                plan_log.info("Repeated break title labeled %r", label)
            seen.add(task.title.strip().casefold())
    titles = {}
    for position, task in enumerate(plan.tasks, start=1):
        title = task.title.strip().casefold()
        if not title:
            raise ValueError(f"Empty task title at position {position}")
        if title in titles:
            raise DuplicateTaskTitle(task.title.strip(), titles[title], position)
        titles[title] = position
    total = sum(task.minutes for task in plan.tasks)
    if plan.available_minutes is not None and total > plan.available_minutes:
        raise TimeLimitExceeded(total, plan.available_minutes)
    return plan


class PreferenceValues(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    preferred_language: Literal["en-IN", "te-IN"] | None = None
    focus_minutes: int | None = Field(default=None, ge=1, le=180)
    daily_available_minutes: int | None = Field(default=None, ge=1, le=1440)


class PreferenceSave(UserRequest, PreferenceValues):
    confirmed: Literal[True]


def get_preferences(user_id: str):
    with database() as connection:
        row = connection.execute(
            "SELECT preferred_language, focus_minutes, daily_available_minutes, updated_at "
            "FROM os_preferences WHERE user_id = ?", (user_id,),
        ).fetchone()
    return dict(row) if row else {
        "preferred_language": None, "focus_minutes": None,
        "daily_available_minutes": None, "updated_at": None,
    }


@app.get("/api/memory")
def read_memory(user_id: str = Query(min_length=1, max_length=128)):
    return get_preferences(user_id)


@app.put("/api/memory")
def save_memory(request: PreferenceSave):
    if all(value is None for value in (
        request.preferred_language, request.focus_minutes, request.daily_available_minutes
    )):
        raise HTTPException(422, "Set at least one preference or delete saved memory")
    with database() as connection:
        connection.execute(
            """INSERT INTO os_preferences
            (user_id, preferred_language, focus_minutes, daily_available_minutes, updated_at)
            VALUES (?, ?, ?, ?, ?) ON CONFLICT(user_id) DO UPDATE SET
            preferred_language = excluded.preferred_language,
            focus_minutes = excluded.focus_minutes,
            daily_available_minutes = excluded.daily_available_minutes,
            updated_at = excluded.updated_at""",
            (request.user_id, request.preferred_language, request.focus_minutes,
             request.daily_available_minutes, utc_now()),
        )
        row = connection.execute(
            "SELECT preferred_language, focus_minutes, daily_available_minutes, updated_at "
            "FROM os_preferences WHERE user_id = ?", (request.user_id,),
        ).fetchone()
        return dict(row)


@app.delete("/api/memory")
def delete_memory(user_id: str = Query(min_length=1, max_length=128)):
    with database() as connection:
        connection.execute("DELETE FROM os_preferences WHERE user_id = ?", (user_id,))
    return {"deleted": True}


def message_language(message: str) -> str | None:
    if re.search(r"[\u0c00-\u0c7f]", message):
        return "te-IN"
    if re.search(r"[A-Za-z]", message):
        return "en-IN"
    return None


def short_time_budget(message: str) -> int | None:
    match = re.fullmatch(r"\s*(\d{1,4})\s*(minutes?|mins?|hours?|hrs?)\s*[.!]?\s*", message, re.I)
    if not match:
        return None
    amount = int(match.group(1))
    minutes = amount * (60 if match.group(2).lower().startswith(("hour", "hr")) else 1)
    return minutes if minutes > 0 else None


def daily_plan_requested(message: str) -> bool:
    return bool(re.search(r"\b(?:daily|every day|each day|per day)\b", message, re.I))


def daily_time_budget(message: str) -> int | None:
    if not daily_plan_requested(message):
        return None
    match = re.search(r"\b(\d{1,3})\s*(hours?|hrs?|minutes?|mins?)\b", message, re.I)
    if not match:
        return None
    minutes = int(match.group(1)) * (60 if match.group(2).lower().startswith(("hour", "hr")) else 1)
    return minutes if 0 < minutes <= 1440 else None


def stated_time_budget(message: str) -> int | None:
    explicit = daily_time_budget(message) or short_time_budget(message)
    if explicit is not None:
        return explicit
    match = re.search(r"\b(\d{1,4})\s*(hours?|hrs?|minutes?|mins?)\b", message, re.I)
    if not match:
        return None
    amount = int(match.group(1))
    minutes = amount * (60 if match.group(2).lower().startswith(("hour", "hr")) else 1)
    return minutes if minutes > 0 else None


def log_plan_rejection(attempt: int, exc: Exception) -> None:
    # Preserve validation messages and locations without logging model input.
    reason = (json.dumps(exc.errors(include_input=False, include_url=False), default=str)
              if isinstance(exc, ValidationError) else str(exc))
    plan_log.warning("Plan attempt %d rejected: %s: %s", attempt, type(exc).__name__, reason)


def finish_plan(plan: ModelPlan, message: str, language: str | None, fallback: bool = False) -> ModelPlan:
    if fallback:
        if language == "te-IN":
            plan.reply = "మీ ప్రణాళిక సిద్ధంగా ఉంది." if plan.tasks else "మీ లక్ష్యం గురించి మరికొంత సమాచారం చెప్పగలరా?"
        else:
            plan.reply = "Here is your plan." if plan.tasks else "Could you share more details about your goal?"
    if daily_plan_requested(message):
        notice = ("ఈ ప్రణాళిక ఈరోజు కోసం మాత్రమే. రోజువారీ పునరావృత షెడ్యూల్ ప్రస్తుతం అందుబాటులో లేదు."
                  if language == "te-IN" else
                  "This plan is for today. Repeating daily schedules are not supported yet.")
        plan.reply = plan.reply[:3900].rstrip() + "\n\n" + notice
    return plan


def allocate_remaining_minutes(plan: ModelPlan, budget: int, total: int) -> None:
    # Keep breaks intact and distribute unused time across learning activities.
    activities = [task for task in plan.tasks
                  if not re.search(r"\bbreak\b|విరామ", task.title, re.I)]
    if not activities:
        raise ValueError("A time budget requires at least one learning activity")
    remaining = budget - total
    weight = sum(task.minutes for task in activities)
    shares = [(remaining * task.minutes // weight, remaining * task.minutes % weight)
              for task in activities]
    extra = remaining - sum(share for share, _ in shares)
    order = sorted(range(len(activities)), key=lambda index: shares[index][1], reverse=True)
    for index, task in enumerate(activities):
        task.minutes += shares[index][0]
    for index in order[:extra]:
        activities[index].minutes += 1


def validate_plan_time(plan: ModelPlan, message: str, preferences: dict | None) -> None:
    explicit_budget = stated_time_budget(message)
    limit = explicit_budget or (preferences or {}).get("daily_available_minutes")
    total = sum(task.minutes for task in plan.tasks)
    if limit is not None and total > limit:
        raise TimeLimitExceeded(total, limit)
    if limit is not None:
        plan.available_minutes = limit
    if explicit_budget and explicit_budget <= 1440:
        if not plan.tasks and re.search(r"\bplan\b", message, re.I):
            raise ValueError("Expected tasks for the supplied time budget")
        if plan.tasks and total < explicit_budget:
            allocate_remaining_minutes(plan, explicit_budget, total)


def validate_reply_language(plan: ModelPlan, language: str | None) -> None:
    has_telugu = bool(re.search(r"[\u0c00-\u0c7f]", plan.reply))
    if language == "te-IN" and not has_telugu:
        raise ValueError("Expected a Telugu script reply")
    if language == "en-IN" and has_telugu:
        raise ValueError("Expected an English reply")


def generate_plan(message: str, response_language: str | None = None,
                  preferences: dict | None = None, history: list[ChatTurn] | None = None) -> ModelPlan:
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
                "when useful. Give every task a unique title, including each break. "
                "For repeated breaks use distinct titles such as Short break after review "
                "and Short break after practice. If essential information "
                "is missing, ask a question in reply and return an empty tasks array. "
                "Never claim tasks have been saved. Use the current message's language. "
                "Use the conversation history to understand follow-up answers. If the user "
                "supplies a time budget after you asked for it, use the earlier goal and "
                "produce the plan with that budget. Do not ask for information already provided. "
                + ("Write the reply and task titles in English using Latin script. "
                   if response_language == "en-IN" else
                   "Write the reply and task titles in Telugu using Telugu script. "
                   "Use Telugu script for Telugu words even for romanized input. "
                   if response_language == "te-IN" else "")
                + ("Saved user preferences: " + json.dumps(preferences) + ". "
                   "Use focus_minutes as a preferred focus session length. A task can span multiple "
                   "sessions. Do not split tasks into one task per focus minute. Use daily_available_minutes "
                   "as the default time budget only when the user gives no time budget. "
                   "Explicit instructions in the current message take precedence. "
                   if preferences else "")
                + ("The user requested a daily plan. Recurring scheduling is unavailable. "
                   "Create a plan for today only. When a daily time budget is given, "
                   "aim to allocate that many minutes across tasks and breaks without exceeding it. "
                   "The app will explain the scheduling limit. "
                   if daily_plan_requested(message) else "")
                + "Schema: " + json.dumps(schema, ensure_ascii=False)
            ),
        },
        *[turn.model_dump() for turn in (history or [])],
        {"role": "user", "content": message},
    ]
    candidate = None
    for attempt in range(1, 3):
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
        except Exception as exc:
            plan_log.warning("Plan attempt %d service failure: %s", attempt, type(exc).__name__)
            if candidate is not None:
                return finish_plan(candidate, message, response_language, fallback=True)
            raise HTTPException(503, "Planning service unavailable") from None

        try:
            choice = result.choices[0]
            plan = parse_plan(choice.message.content, choice.finish_reason, label_repeated_breaks=True)
            validate_plan_time(plan, message, preferences)
        except TimeLimitExceeded as exc:
            log_plan_rejection(attempt, exc)
            if attempt == 1:
                messages = messages + [{
                    "role": "user",
                    "content": (
                        f"The previous plan totaled {exc.total} minutes including breaks, "
                        f"but the limit is {exc.limit} minutes. Return a complete plan "
                        "within that limit using the same schema."
                    ),
                }]
                continue
            if candidate is not None:
                return finish_plan(candidate, message, response_language, fallback=True)
            raise HTTPException(502, {
                "message": "Plan exceeds available time",
                "total_minutes": exc.total, "available_minutes": exc.limit,
            }) from None
        except (AttributeError, IndexError, TypeError, ValueError, ValidationError) as exc:
            log_plan_rejection(attempt, exc)
            if attempt == 1:
                correction = str(exc) if type(exc) is ValueError and str(exc).startswith("Expected exactly ") else ""
                if isinstance(exc, DuplicateTaskTitle):
                    correction = (f"Duplicate title: {exc.title!r}. Give every task a unique title, "
                                  "including each break, using its position or purpose.")
                messages = messages + [{
                    "role": "user",
                    "content": (
                        "The previous response was invalid. Return a complete JSON object "
                        "matching the schema. " + correction
                    ),
                }]
                continue
            break

        # A valid plan remains usable even if its reply language is wrong.
        try:
            validate_reply_language(plan, response_language)
        except ValueError as exc:
            log_plan_rejection(attempt, exc)
            candidate = plan
            if attempt == 1:
                messages = messages + [{
                    "role": "user",
                    "content": (
                        f"{exc}. Return the same valid tasks and time budget, "
                        f"with the reply in {response_language}."
                    ),
                }]
                continue
            return finish_plan(candidate, message, response_language, fallback=True)
        return finish_plan(plan, message, response_language)

    if candidate is not None:
        return finish_plan(candidate, message, response_language, fallback=True)
    raise HTTPException(502, {
        "code": "plan_generation_failed",
        "message": "We couldn't create your plan this time. Please try again.",
    })


@app.get("/api/health")
def health():
    with database() as connection:
        connection.execute("SELECT 1").fetchone()
    return {"status": "ok"}


@app.post("/api/chat")
def chat(request: ChatRequest):
    saved = get_preferences(request.user_id)
    preferences = {key: value for key, value in saved.items() if key != "updated_at" and value is not None}
    language = (message_language(request.message) or request.response_language
                or preferences.get("preferred_language") or "en-IN")
    options = {}
    if preferences:
        options["preferences"] = preferences
    if request.history:
        options["history"] = request.history
    proposal = generate_plan(request.message, language, **options)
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
        connection.execute("BEGIN IMMEDIATE")
        active = connection.execute(
            "SELECT * FROM os_focus_sessions WHERE user_id = ? AND state = 'active'",
            (user_id,),
        ).fetchone()
        if active is not None:
            advance_focus(connection, active, utc_datetime())
        rows = connection.execute(
            "SELECT * FROM os_tasks WHERE user_id = ? ORDER BY id", (user_id,)
        ).fetchall()
        return [dict(row) for row in rows]


class FocusStart(UserRequest):
    task_id: int = Field(gt=0)
    planned_minutes: int | None = Field(default=None, gt=0, le=1440)


class FocusCheckIn(UserRequest):
    outcome: Literal["completed", "partly_done", "reschedule"]
    scheduled_at: datetime | None = None

    @model_validator(mode="after")
    def validate_schedule(self):
        if self.outcome == "reschedule":
            if self.scheduled_at is None or self.scheduled_at.utcoffset() is None:
                raise ValueError("Rescheduling requires a timezone aware scheduled_at")
        elif self.scheduled_at is not None:
            raise ValueError("scheduled_at is only valid when rescheduling")
        return self


def focus_row(connection, session_id: int, user_id: str):
    row = connection.execute(
        "SELECT * FROM os_focus_sessions WHERE id = ? AND user_id = ?",
        (session_id, user_id),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Focus session not found")
    return row


def elapsed_at(row, now: datetime) -> float:
    elapsed = row["elapsed_seconds"]
    if row["state"] == "active":
        elapsed += max(0, (now - datetime.fromisoformat(row["running_since"])).total_seconds())
    return min(row["planned_minutes"] * 60, elapsed)


def finish_focus(connection, row, now: datetime, elapsed: float):
    connection.execute(
        """UPDATE os_focus_sessions SET state = 'awaiting_confirmation',
        elapsed_seconds = ?, running_since = NULL, ended_at = ? WHERE id = ?""",
        (elapsed, utc_string(now), row["id"]),
    )
    connection.execute(
        "UPDATE os_tasks SET status = 'awaiting_confirmation' WHERE id = ? AND user_id = ?",
        (row["task_id"], row["user_id"]),
    )


def advance_focus(connection, row, now: datetime):
    if row["state"] == "active" and elapsed_at(row, now) >= row["planned_minutes"] * 60:
        deadline = datetime.fromisoformat(row["running_since"]) + timedelta(
            seconds=row["planned_minutes"] * 60 - row["elapsed_seconds"]
        )
        finish_focus(connection, row, deadline, row["planned_minutes"] * 60)
        return focus_row(connection, row["id"], row["user_id"])
    return row


def focus_payload(connection, row, now: datetime):
    task = connection.execute(
        "SELECT title FROM os_tasks WHERE id = ? AND user_id = ?",
        (row["task_id"], row["user_id"]),
    ).fetchone()
    elapsed = elapsed_at(row, now)
    return {
        "id": row["id"], "user_id": row["user_id"], "task_id": row["task_id"],
        "task_title": task["title"], "planned_minutes": row["planned_minutes"],
        "state": row["state"], "started_at": row["started_at"],
        "running_since": row["running_since"], "ended_at": row["ended_at"],
        "elapsed_seconds": math.floor(elapsed),
        "remaining_seconds": math.ceil(row["planned_minutes"] * 60 - elapsed),
    }


@app.get("/api/focus")
def current_focus(user_id: str = Query(min_length=1, max_length=128)):
    now = utc_datetime()
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            """SELECT * FROM os_focus_sessions WHERE user_id = ?
            AND state IN ('active', 'paused', 'awaiting_confirmation')""",
            (user_id,),
        ).fetchone()
        if row is None:
            return {"session": None}
        row = advance_focus(connection, row, now)
        return {"session": focus_payload(connection, row, now)}


@app.post("/api/focus/start")
def start_focus(request: FocusStart):
    now = utc_datetime()
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            """SELECT id FROM os_focus_sessions WHERE user_id = ?
            AND state IN ('active', 'paused', 'awaiting_confirmation')""",
            (request.user_id,),
        ).fetchone()
        if existing:
            raise HTTPException(409, "Finish or check in to your existing focus session first")
        task = connection.execute(
            "SELECT * FROM os_tasks WHERE id = ? AND user_id = ?",
            (request.task_id, request.user_id),
        ).fetchone()
        if task is None:
            raise HTTPException(404, "Task not found")
        if task["status"] not in ("pending", "partly_done"):
            raise HTTPException(409, "Task cannot be started in its current state")
        blocked = connection.execute("""SELECT t.title FROM os_task_dependencies d JOIN os_tasks t
            ON t.id = d.depends_on AND t.user_id = d.user_id
            WHERE d.user_id = ? AND d.task_id = ? AND t.status != 'completed'""",
            (request.user_id, request.task_id)).fetchall()
        if blocked:
            raise HTTPException(409, "Complete prerequisite tasks before starting this task")
        duration = request.planned_minutes or task["minutes"]
        stamp = utc_string(now)
        cursor = connection.execute(
            """INSERT INTO os_focus_sessions
            (user_id, task_id, planned_minutes, state, started_at, running_since)
            VALUES (?, ?, ?, 'active', ?, ?)""",
            (request.user_id, request.task_id, duration, stamp, stamp),
        )
        connection.execute(
            "UPDATE os_tasks SET status = 'in_progress' WHERE id = ? AND user_id = ?",
            (request.task_id, request.user_id),
        )
        row = focus_row(connection, cursor.lastrowid, request.user_id)
        return {"session": focus_payload(connection, row, now)}


def change_focus(session_id: int, request: UserRequest, action: str):
    now = utc_datetime()
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = advance_focus(connection, focus_row(connection, session_id, request.user_id), now)
        state = row["state"]
        if action == "pause" and state == "active":
            connection.execute(
                """UPDATE os_focus_sessions SET state = 'paused', elapsed_seconds = ?,
                running_since = NULL WHERE id = ?""",
                (elapsed_at(row, now), session_id),
            )
        elif action == "resume" and state == "paused":
            connection.execute(
                "UPDATE os_focus_sessions SET state = 'active', running_since = ? WHERE id = ?",
                (utc_string(now), session_id),
            )
        elif action == "end" and state in ("active", "paused"):
            finish_focus(connection, row, now, elapsed_at(row, now))
        elif not (action == "end" and state == "awaiting_confirmation"):
            raise HTTPException(409, "Action is unavailable in the current session state")
        row = focus_row(connection, session_id, request.user_id)
        return {"session": focus_payload(connection, row, now)}


@app.post("/api/focus/{session_id}/pause")
def pause_focus(session_id: int, request: UserRequest):
    return change_focus(session_id, request, "pause")


@app.post("/api/focus/{session_id}/resume")
def resume_focus(session_id: int, request: UserRequest):
    return change_focus(session_id, request, "resume")


@app.post("/api/focus/{session_id}/end")
def end_focus(session_id: int, request: UserRequest):
    return change_focus(session_id, request, "end")


@app.post("/api/focus/{session_id}/check-in")
def check_in(session_id: int, request: FocusCheckIn):
    now = utc_datetime()
    if request.scheduled_at is not None and request.scheduled_at <= now:
        raise HTTPException(422, "Scheduled time must be in the future")
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = focus_row(connection, session_id, request.user_id)
        if row["state"] != "awaiting_confirmation":
            raise HTTPException(409, "Session is not awaiting confirmation")
        status = "pending" if request.outcome == "reschedule" else request.outcome
        scheduled = utc_string(request.scheduled_at) if request.scheduled_at else None
        connection.execute(
            "UPDATE os_tasks SET status = ?, scheduled_at = ?, completed_at = ? WHERE id = ? AND user_id = ?",
            (status, scheduled, utc_string(now) if status == "completed" else None, row["task_id"], request.user_id),
        )
        connection.execute(
            "UPDATE os_focus_sessions SET state = 'ended' WHERE id = ?", (session_id,),
        )
        task = connection.execute(
            "SELECT * FROM os_tasks WHERE id = ? AND user_id = ?",
            (row["task_id"], request.user_id),
        ).fetchone()
        return {"task": dict(task), "session_id": session_id, "status": "ended"}


@app.get("/api/progress")
def progress(user_id: str = Query(min_length=1, max_length=128)):
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        now = utc_datetime()
        today = now.astimezone(IST).date()
        active = connection.execute(
            "SELECT * FROM os_focus_sessions WHERE user_id = ? AND state = 'active'",
            (user_id,),
        ).fetchone()
        if active is not None:
            advance_focus(connection, active, now)
        counts = connection.execute(
            "SELECT status, COUNT(*) AS count FROM os_tasks WHERE user_id = ? GROUP BY status",
            (user_id,),
        ).fetchall()
        by_status = {row["status"]: row["count"] for row in counts}
        sessions = connection.execute(
            """SELECT s.*, t.title AS task_title FROM os_focus_sessions s
            JOIN os_tasks t ON t.id = s.task_id AND t.user_id = s.user_id
            WHERE s.user_id = ? ORDER BY s.started_at DESC, s.id DESC""",
            (user_id,),
        ).fetchall()
        week = {(today - timedelta(days=offset)).isoformat(): {
            "date": (today - timedelta(days=offset)).isoformat(), "focus_minutes": 0,
            "sessions": 0, "tasks_created": 0,
        } for offset in range(6, -1, -1)}
        for task in connection.execute("SELECT created_at FROM os_tasks WHERE user_id = ?", (user_id,)):
            day = datetime.fromisoformat(task["created_at"]).astimezone(IST).date().isoformat()
            if day in week:
                week[day]["tasks_created"] += 1
        weekly_seconds = {day: 0.0 for day in week}
        total_seconds = 0.0
        todays_sessions = []
        for session in sessions:
            elapsed = elapsed_at(session, now)
            total_seconds += elapsed
            session_day = datetime.fromisoformat(session["started_at"]).astimezone(IST).date().isoformat()
            if session_day in week:
                week[session_day]["sessions"] += 1
                weekly_seconds[session_day] += elapsed
            if session_day == today.isoformat():
                todays_sessions.append({
                    "id": session["id"], "task_id": session["task_id"],
                    "task_title": session["task_title"], "state": session["state"],
                    "started_at": session["started_at"], "elapsed_seconds": math.floor(elapsed),
                })
        for day in week:
            week[day]["focus_minutes"] = round(weekly_seconds[day] / 60, 2)
        return {
            "week": list(week.values()),
            "has_data": bool(counts or sessions),
            "completed_tasks": by_status.get("completed", 0),
            "open_tasks": sum(by_status.get(status, 0) for status in ("pending", "in_progress", "partly_done")),
            "awaiting_confirmation_tasks": by_status.get("awaiting_confirmation", 0),
            "total_focus_minutes": round(total_seconds / 60, 2),
            "today": {"date": today.isoformat(), "timezone": "Asia/Kolkata", "sessions": todays_sessions},
        }


from .voice import router as voice_router

app.include_router(voice_router)

from .calendar_habits import router as calendar_habits_router

app.include_router(calendar_habits_router)

from .workspace import router as workspace_router

app.include_router(workspace_router)


from .productivity import router as productivity_router

app.include_router(productivity_router)

from .execution import router as execution_router
app.include_router(execution_router)

from .studio import router as studio_router
app.include_router(studio_router)

from .reports import router as reports_router
app.include_router(reports_router)

from .automation import router as automation_router
app.include_router(automation_router)

from .knowledge import router as knowledge_router
app.include_router(knowledge_router)
