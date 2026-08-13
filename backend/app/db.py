"""SQLite 持久化层（任务记录 + 历史事件 + 历史方案）"""
from __future__ import annotations
import sqlite3
from pathlib import Path
from . import config


def _conn() -> sqlite3.Connection:
    Path(config.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(config.DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL;")
    return c


def init_db() -> None:
    c = _conn()
    try:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                task_id      TEXT PRIMARY KEY,
                created_at   TEXT NOT NULL,
                status       TEXT NOT NULL,
                constraints  TEXT NOT NULL,
                input_summary TEXT,
                plans        TEXT,
                report       TEXT,
                summary      TEXT,
                recommended  TEXT
            );
            CREATE TABLE IF NOT EXISTS task_events (
                task_id   TEXT NOT NULL,
                seq       INTEGER NOT NULL,
                event     TEXT NOT NULL,
                PRIMARY KEY (task_id, seq)
            );
            CREATE INDEX IF NOT EXISTS idx_events_task ON task_events(task_id);
            """
        )
        c.commit()
    finally:
        c.close()


def save_task(task_id: str, created_at: str, status: str, constraints: str,
              input_summary: str, plans: str, report: str, summary: str, recommended: str) -> None:
    c = _conn()
    try:
        c.execute(
            """INSERT INTO tasks(task_id,created_at,status,constraints,input_summary,plans,report,summary,recommended)
               VALUES(?,?,?,?,?,?,?,?,?)
               ON CONFLICT(task_id) DO UPDATE SET
                 status=excluded.status, plans=excluded.plans, report=excluded.report,
                 summary=excluded.summary, recommended=excluded.recommended;""",
            (task_id, created_at, status, constraints, input_summary, plans, report, summary, recommended),
        )
        c.commit()
    finally:
        c.close()


def save_event(task_id: str, seq: int, event: str) -> None:
    c = _conn()
    try:
        c.execute("INSERT OR REPLACE INTO task_events(task_id,seq,event) VALUES(?,?,?)",
                  (task_id, seq, event))
        c.commit()
    finally:
        c.close()


def get_task(task_id: str):
    c = _conn()
    try:
        row = c.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
        return dict(row) if row else None
    finally:
        c.close()


def get_events(task_id: str):
    c = _conn()
    try:
        rows = c.execute("SELECT event FROM task_events WHERE task_id=? ORDER BY seq", (task_id,)).fetchall()
        return [r["event"] for r in rows]
    finally:
        c.close()


def list_tasks(limit: int = 50):
    c = _conn()
    try:
        rows = c.execute(
            "SELECT task_id,created_at,status,input_summary,recommended,summary FROM tasks ORDER BY created_at DESC LIMIT ?",
            (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        c.close()
