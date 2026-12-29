"""User-enabled rules that create local suggestions without changing tasks."""
from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import Field

from .main import IST, UserRequest, database, utc_datetime, utc_now, utc_string

router = APIRouter()
UserId = Annotated[str, Query(min_length=1, max_length=128)]


class RuleSave(UserRequest):
    title: str = Field(min_length=1, max_length=200)
    trigger_type: Literal["deadline", "overdue", "habit", "milestone", "new_day"]
    enabled: bool = True


def rule_row(db, user, rid):
    row = db.execute("SELECT * FROM os_automations WHERE id = ? AND user_id = ?", (rid, user)).fetchone()
    if not row:
        raise HTTPException(404, "Rule not found")
    return row


@router.get("/api/automations")
def list_rules(user_id: UserId):
    with database() as db:
        return [dict(row) for row in db.execute("SELECT * FROM os_automations WHERE user_id = ? ORDER BY id", (user_id,))]


@router.post("/api/automations", status_code=201)
def create_rule(request: RuleSave):
    if not request.title.strip():
        raise HTTPException(422, "Enter a rule name")
    with database() as db:
        now = utc_now()
        cursor = db.execute("""INSERT INTO os_automations (user_id, title, trigger_type, enabled, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)""", (request.user_id, request.title.strip(), request.trigger_type, request.enabled, now, now))
        return dict(rule_row(db, request.user_id, cursor.lastrowid))


@router.put("/api/automations/{rule_id}")
def update_rule(rule_id: int, request: RuleSave):
    if not request.title.strip():
        raise HTTPException(422, "Enter a rule name")
    with database() as db:
        rule_row(db, request.user_id, rule_id)
        db.execute("""UPDATE os_automations SET title = ?, trigger_type = ?, enabled = ?, updated_at = ?
            WHERE id = ? AND user_id = ?""", (request.title.strip(), request.trigger_type, request.enabled,
                                              utc_now(), rule_id, request.user_id))
        return dict(rule_row(db, request.user_id, rule_id))


@router.delete("/api/automations/{rule_id}")
def delete_rule(rule_id: int, user_id: UserId):
    with database() as db:
        rule_row(db, user_id, rule_id)
        db.execute("DELETE FROM os_automations WHERE id = ? AND user_id = ?", (rule_id, user_id))
    return {"deleted": True}


@router.get("/api/automations/history")
def run_history(user_id: UserId):
    with database() as db:
        return [dict(row) for row in db.execute("""SELECT r.*, a.title FROM os_automation_runs r
            JOIN os_automations a ON a.id = r.rule_id AND a.user_id = r.user_id
            WHERE r.user_id = ? ORDER BY r.id DESC LIMIT 100""", (user_id,))]


@router.post("/api/automations/run")
def run_rules(request: UserRequest):
    now = utc_datetime()
    today = now.astimezone(IST).date()
    count = 0
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        rules = db.execute("SELECT * FROM os_automations WHERE user_id = ? AND enabled = 1", (request.user_id,)).fetchall()
        tasks = db.execute("SELECT * FROM os_tasks WHERE user_id = ? AND status IN ('pending', 'partly_done')",
                           (request.user_id,)).fetchall()
        for rule in rules:
            kind = rule["trigger_type"]
            entries = []
            if kind == "new_day":
                entries = [(str(today), "Review today's plan")]
            elif kind == "deadline":
                entries = [(f"{t['id']}:{t['due_date']}", f"Deadline approaching: {t['title']}") for t in tasks
                           if t["due_date"] and today.isoformat() <= t["due_date"] <= (today + timedelta(days=1)).isoformat()]
            elif kind == "overdue":
                entries = [(f"{t['id']}:{t['scheduled_at']}", f"Review schedule: {t['title']}") for t in tasks
                           if t["scheduled_at"] and datetime.fromisoformat(t["scheduled_at"]) +
                           timedelta(minutes=t["minutes"]) <= now]
            elif kind == "habit":
                entries = [(f"{r['habit_id']}:{r['day']}", f"Habit checked: {r['title']}") for r in db.execute(
                    """SELECT c.*, h.title FROM os_habit_checkins c JOIN os_habits h ON h.id = c.habit_id
                    WHERE h.user_id = ? AND c.day = ?""", (request.user_id, today.isoformat()))]
            elif kind == "milestone":
                entries = [(str(r["id"]), f"Milestone completed: {r['title']}") for r in db.execute(
                    "SELECT * FROM os_milestones WHERE user_id = ? AND completed = 1", (request.user_id,))]
            for key, title in entries:
                cursor = db.execute("""INSERT OR IGNORE INTO os_automation_runs
                    (user_id, rule_id, source_key, outcome, created_at) VALUES (?, ?, ?, ?, ?)""",
                    (request.user_id, rule["id"], key, "Suggestion created", utc_string(now)))
                if cursor.rowcount:
                    db.execute("""INSERT OR IGNORE INTO os_notifications
                        (user_id, source_key, category, title, created_at) VALUES (?, ?, 'automation', ?, ?)""",
                        (request.user_id, f"automation:{rule['id']}:{key}", title, utc_string(now)))
                    count += 1
    return {"created": count}
