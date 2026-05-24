"""
database.py — SQLite persistence layer for TodoCLI.

All SQL lives here; the rest of the app talks only to the functions below.
"""

import sqlite3
from pathlib import Path
from datetime import datetime, date
from typing import Optional

# Store the DB next to this file so it survives across runs from any CWD.
DB_PATH = Path(__file__).parent / "todos.db"


# ---------------------------------------------------------------------------
# Connection helper
# ---------------------------------------------------------------------------

def _get_connection() -> sqlite3.Connection:
    """Return a connection with row_factory so rows behave like dicts."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    # Enforce foreign keys (good practice even if we don't use them yet).
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ---------------------------------------------------------------------------
# Schema bootstrap
# ---------------------------------------------------------------------------

def init_db() -> None:
    """Create the todos table if it doesn't already exist."""
    with _get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS todos (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT    NOT NULL,
                description TEXT    NOT NULL DEFAULT '',
                priority    TEXT    NOT NULL DEFAULT 'medium'
                                    CHECK(priority IN ('high', 'medium', 'low')),
                due_date    TEXT,           -- stored as ISO-8601 YYYY-MM-DD or NULL
                done        INTEGER NOT NULL DEFAULT 0,  -- 0 = pending, 1 = done
                created_at  TEXT    NOT NULL
            )
        """)


# ---------------------------------------------------------------------------
# CRUD operations
# ---------------------------------------------------------------------------

def create_todo(
    title: str,
    description: str = "",
    priority: str = "medium",
    due_date: Optional[str] = None,
) -> sqlite3.Row:
    """
    Insert a new todo and return the full row.

    Edge case handled (line ~60 area): due_date is stored only if it parses
    as a valid YYYY-MM-DD date.  Any garbage value is rejected here so the
    rest of the app can always trust the format.
    """
    _validate_due_date(due_date)   # raises ValueError on bad input
    created_at = datetime.now().isoformat(sep=" ", timespec="seconds")

    with _get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO todos (title, description, priority, due_date, done, created_at)
            VALUES (?, ?, ?, ?, 0, ?)
            """,
            (title.strip(), description.strip(), priority.lower(), due_date, created_at),
        )
        new_id = cursor.lastrowid
        # Read within the same connection so the uncommitted row is visible.
        return conn.execute("SELECT * FROM todos WHERE id = ?", (new_id,)).fetchone()


def get_todo_by_id(todo_id: int) -> Optional[sqlite3.Row]:
    """Return a single todo row or None if not found."""
    with _get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM todos WHERE id = ?", (todo_id,)
        ).fetchone()
    return row


def list_todos(
    filter_done: Optional[bool] = None,
    priority: Optional[str] = None,
    search: Optional[str] = None,
) -> list[sqlite3.Row]:
    """
    Return todos, optionally filtered.

    Args:
        filter_done: True → only completed; False → only pending; None → all.
        priority:    'high' / 'medium' / 'low' or None for all.
        search:      Case-insensitive substring match on title + description.
    """
    query = "SELECT * FROM todos WHERE 1=1"
    params: list = []

    if filter_done is not None:
        query += " AND done = ?"
        params.append(1 if filter_done else 0)

    if priority:
        query += " AND priority = ?"
        params.append(priority.lower())

    if search:
        # Use LIKE on both title and description for a quick full-text feel.
        query += " AND (title LIKE ? OR description LIKE ?)"
        like = f"%{search}%"
        params.extend([like, like])

    # Sort: pending before done, then by due date (NULLs last), then priority rank.
    query += """
        ORDER BY done ASC,
                 CASE WHEN due_date IS NULL THEN 1 ELSE 0 END ASC,
                 due_date ASC,
                 CASE priority
                     WHEN 'high'   THEN 1
                     WHEN 'medium' THEN 2
                     WHEN 'low'    THEN 3
                 END ASC
    """

    with _get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return rows


def update_todo(
    todo_id: int,
    title: Optional[str] = None,
    description: Optional[str] = None,
    priority: Optional[str] = None,
    due_date: Optional[str] = None,   # pass "" to clear the due date
) -> Optional[sqlite3.Row]:
    """
    Partial update: only the fields that are explicitly passed get changed.

    Edge case: passing due_date="" clears it (sets NULL in DB) so users can
    remove a deadline they no longer care about without deleting the whole todo.
    """
    existing = get_todo_by_id(todo_id)
    if existing is None:
        return None

    # Build SET clause dynamically from whatever was supplied.
    updates: dict = {}
    if title is not None:
        updates["title"] = title.strip()
    if description is not None:
        updates["description"] = description.strip()
    if priority is not None:
        updates["priority"] = priority.lower()
    if due_date is not None:
        if due_date == "":
            updates["due_date"] = None          # explicit clear
        else:
            _validate_due_date(due_date)        # raises on bad format
            updates["due_date"] = due_date

    if not updates:
        return existing                         # nothing to do

    set_clause = ", ".join(f"{col} = ?" for col in updates)
    values = list(updates.values()) + [todo_id]

    with _get_connection() as conn:
        conn.execute(f"UPDATE todos SET {set_clause} WHERE id = ?", values)

    return get_todo_by_id(todo_id)


def toggle_done(todo_id: int) -> Optional[sqlite3.Row]:
    """Flip the done flag for a todo.  Returns updated row or None."""
    existing = get_todo_by_id(todo_id)
    if existing is None:
        return None
    with _get_connection() as conn:
        conn.execute(
            "UPDATE todos SET done = NOT done WHERE id = ?", (todo_id,)
        )
    return get_todo_by_id(todo_id)


def delete_todo(todo_id: int) -> bool:
    """Delete a todo.  Returns True if a row was deleted, False if not found."""
    with _get_connection() as conn:
        cursor = conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
    return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# Stats helper (used by the dashboard)
# ---------------------------------------------------------------------------

def get_stats() -> dict:
    """Return aggregate counts for the dashboard."""
    with _get_connection() as conn:
        total     = conn.execute("SELECT COUNT(*) FROM todos").fetchone()[0]
        done      = conn.execute("SELECT COUNT(*) FROM todos WHERE done=1").fetchone()[0]
        overdue   = conn.execute(
            "SELECT COUNT(*) FROM todos WHERE done=0 AND due_date < ?",
            (date.today().isoformat(),),
        ).fetchone()[0]
        due_today = conn.execute(
            "SELECT COUNT(*) FROM todos WHERE done=0 AND due_date = ?",
            (date.today().isoformat(),),
        ).fetchone()[0]
    return {
        "total": total,
        "done": done,
        "pending": total - done,
        "overdue": overdue,
        "due_today": due_today,
    }


# ---------------------------------------------------------------------------
# Internal validation
# ---------------------------------------------------------------------------

def _validate_due_date(due_date: Optional[str]) -> None:
    """
    Raise ValueError if due_date is set but not a valid YYYY-MM-DD string.

    This is the edge case guard referenced in ANSWERS.md Q3.
    Without this check a caller could store "tomorrow" or "31-12-2025" which
    would silently corrupt every date comparison and sort in list_todos().
    """
    if due_date is None or due_date == "":
        return
    try:
        datetime.strptime(due_date, "%Y-%m-%d")
    except ValueError:
        raise ValueError(
            f"Invalid due date '{due_date}'. Expected format: YYYY-MM-DD (e.g. 2025-12-31)"
        )
