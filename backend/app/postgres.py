"""Small PostgreSQL adapter for the SQL used by the SQLite workspace."""
import re
from threading import Lock

_SCHEMA_READY = set()
_SCHEMA_LOCK = Lock()
_SERIAL_TABLES = {
    "os_plans", "os_tasks", "os_focus_sessions", "os_automations",
    "os_automation_runs", "os_routines", "os_notifications", "os_projects",
    "os_goals", "os_milestones", "os_note_folders", "os_notes",
    "os_calendar_events", "os_habits",
}


def postgres_sql(sql):
    sql = re.sub(r"\bjulianday\(([^()]*)\)", r"CAST(\1 AS timestamptz)", sql, flags=re.I)
    ignore = bool(re.search(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", sql, re.I))
    if ignore:
        sql = re.sub(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT INTO", sql, flags=re.I)
        sql = sql.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"
    return sql.replace("?", "%s")


class Result:
    def __init__(self, cursor=None, lastrowid=None):
        self.cursor = cursor
        self.lastrowid = lastrowid
        self.rowcount = cursor.rowcount if cursor else 0

    def fetchone(self):
        return self.cursor.fetchone() if self.cursor else None

    def fetchall(self):
        return self.cursor.fetchall() if self.cursor else []

    def __iter__(self):
        return iter(self.cursor) if self.cursor else iter(())


class PostgresConnection:
    def __init__(self, url):
        import psycopg
        from psycopg.rows import dict_row
        self.url_key = hash(url)
        self.conn = psycopg.connect(url, row_factory=dict_row)

    def execute(self, sql, params=()):
        pragma = re.fullmatch(r"PRAGMA table_info\((\w+)\)", sql.strip(), re.I)
        if pragma:
            cursor = self.conn.execute(
                "SELECT column_name AS name FROM information_schema.columns "
                "WHERE table_schema = current_schema() AND table_name = %s", (pragma.group(1),))
            return Result(cursor)
        if sql.strip().upper().startswith("PRAGMA "):
            return Result()
        if sql.strip().upper() == "BEGIN IMMEDIATE":
            return Result(self.conn.execute("SELECT pg_advisory_xact_lock(721604831)"))
        converted = postgres_sql(sql)
        insert = re.match(r"\s*INSERT\s+INTO\s+(\w+)", converted, re.I)
        returning = bool(insert and insert.group(1).lower() in _SERIAL_TABLES)
        if returning:
            converted = converted.rstrip().rstrip(";") + " RETURNING id"
        cursor = self.conn.execute(converted, tuple(int(v) if isinstance(v, bool) else v for v in params))
        row = cursor.fetchone() if returning else None
        return Result(cursor, row["id"] if row else None)

    def executescript(self, script):
        with _SCHEMA_LOCK:
            if self.url_key in _SCHEMA_READY:
                return
            self.conn.execute("SELECT pg_advisory_xact_lock(721604831)")
            script = re.sub(r"\bid INTEGER PRIMARY KEY\b", "id BIGSERIAL PRIMARY KEY", script)
            script = re.sub(r"\bREAL\b", "DOUBLE PRECISION", script)
            for statement in script.split(";"):
                if statement.strip():
                    self.conn.execute(statement)
            self.conn.commit()
            _SCHEMA_READY.add(self.url_key)

    def commit(self):
        self.conn.commit()

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        if exc_type:
            self.conn.rollback()
        else:
            self.conn.commit()
