# ANSWERS.md

---

## Q1 — How to Run

**Exact steps on a fresh machine:**

```bash
# 1. Clone the repo
git clone <repo-url>
cd todo-cli

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies (only 2 packages)
pip install -r requirements.txt

# 4. Run
python main.py --help
```

**Python 3.10+ is required.** SQLite ships with Python's standard library — no separate DB install needed.  
The database file `todos.db` is created automatically the first time any command runs.

**Quick smoke test:**

```bash
python main.py add --title "Test task" --priority high --due 2025-12-31
python main.py list
python main.py stats
```

---

## Q2 — Stack Choice

### Why Python + Typer + Rich + SQLite?

**Python** was the obvious choice for a CLI app on a tight timeline:  
the standard library covers everything (SQLite via `sqlite3`, date parsing, path handling), and the ecosystem for beautiful terminal UIs is unmatched.

**Typer** builds a fully typed, auto-documented CLI from plain Python function signatures. It handles argument parsing, help text, and type coercion in ~zero boilerplate — far less friction than `argparse` or `click` while still exposing their full power underneath.

**Rich** is the gold standard for terminal output in Python. Tables, coloured text, panels, and styled prompts all come out-of-the-box with sensible defaults. Without it, matching the same visual quality would require hundreds of ANSI escape codes by hand.

**SQLite** is the correct default for a local persistence store: zero setup, no server process, a single file you can inspect with any DB browser, and it ships with Python. For a personal task manager that will never need concurrent multi-user writes, there's no reason to reach for Postgres or MySQL.

### What would have been a *worse* choice?

**Node.js + Commander + chalk + better-sqlite3** could achieve the same result, but:
- Requires an explicit `npm install` step; no bundled SQLite.
- JavaScript's lack of built-in type safety makes the `priority CHECK` constraint enforcement and date validation more error-prone.
- The resulting `node_modules/` directory dwarfs the entire Python venv in disk size for what is functionally two libraries.

Alternatively, storing data in a **plain JSON file** would be simpler initially but would lose ACID guarantees: a crash mid-write corrupts the file, and querying/sorting requires loading everything into memory — which stops scaling even at a few thousand todos.

---

## Q3 — One Real Edge Case

**What:** Invalid due date strings are caught and rejected at the DB layer before any SQL is executed.

**Where:** `database.py`, function `_validate_due_date()`, approximately line 162.

```python
def _validate_due_date(due_date: Optional[str]) -> None:
    if due_date is None or due_date == "":
        return
    try:
        datetime.strptime(due_date, "%Y-%m-%d")
    except ValueError:
        raise ValueError(
            f"Invalid due date '{due_date}'. Expected format: YYYY-MM-DD ..."
        )
```

This function is called inside both `create_todo()` and `update_todo()` before any `INSERT` or `UPDATE` runs.

**What happens without it:**

SQLite's `TEXT` column accepts any string. If a user passes `"tomorrow"`, `"31-12-2025"` (DD-MM-YYYY), or `"next Friday"` as a due date, SQLite happily stores it. Then:

1. The `ORDER BY due_date ASC` sort in `list_todos()` treats those strings lexicographically, putting `"tomorrow"` between `"2025-09-01"` and `"2026-01-01"` — completely wrong ordering.
2. The overdue check `due_date < date.today().isoformat()` compares `"tomorrow" < "2025-07-01"` — a meaningless comparison that always evaluates to `True` (because `'t' > '2'` in ASCII), silently marking every malformed-date todo as overdue.
3. `display.py`'s `_due_date_text()` calls `date.fromisoformat(due_str)` which crashes with an unhandled exception at render time — the user's entire `list` command blows up.

The validator makes the failure loud, early, and actionable — exactly one place to fix if the date format ever changes.

---

## Q4 — AI Usage

I used Claude (Anthropic) during development. Here is a full account:

| # | What I asked | What it provided |
|---|---|---|
| 1 | "What's the cleanest way to structure a Typer CLI across multiple files?" | Suggested separating commands (`main.py`), SQL (`database.py`), and display (`display.py`) — which I adopted. |
| 2 | "How do I do a partial UPDATE in SQLite where only the fields passed in should change?" | Generated a dynamic `SET` clause builder using a dict and list comprehension. |
| 3 | "How do I colour-code due dates in Rich — overdue red, today yellow, upcoming cyan?" | Provided an initial `_due_date_text()` function using `rich.text.Text`. |
| 4 | "Write a `get_stats()` that counts total, done, pending, overdue, and due-today in one DB connection." | Gave a version that opened four separate connections. |

**Change I made to AI output (Q4, item 4):**

The generated `get_stats()` called `_get_connection()` four separate times — once per `COUNT` query — leaving four connections open inside a single function. I rewrote it to open **one** connection and run all four queries inside the same `with` block:

```python
def get_stats() -> dict:
    with _get_connection() as conn:
        total     = conn.execute("SELECT COUNT(*) FROM todos").fetchone()[0]
        done      = conn.execute("SELECT COUNT(*) FROM todos WHERE done=1").fetchone()[0]
        overdue   = conn.execute(
            "SELECT COUNT(*) FROM todos WHERE done=0 AND due_date < ?",
            (date.today().isoformat(),),
        ).fetchone()[0]
        due_today = conn.execute(...).fetchone()[0]
    return { ... }
```

This is cheaper (one connection open/close cycle instead of four), keeps the reads in the same transaction snapshot, and is consistent with how the rest of `database.py` works. It's a small change but demonstrates that the AI output is a starting point, not a final answer.

---

## Q5 — Honest Gap

**What isn't good enough:** There are no automated tests.

Every command was verified manually during development, but there is no `pytest` suite. This matters because:

- The `update_todo()` partial-update logic has several branches (clear due date, change priority only, change nothing) that are easy to subtly break during a future refactor.
- The overdue detection depends on `date.today()` — testing it properly requires mocking the date, which I didn't set up.

**What I'd do with another day:**

1. Add a `tests/` directory with `pytest` + `pytest-mock`.
2. Write unit tests for `database.py` against a temporary in-memory SQLite DB (`sqlite3.connect(":memory:")`), covering every branch of `_validate_due_date`, `list_todos` filter combinations, and `update_todo` with partial inputs.
3. Add two or three integration tests that spin up the Typer app via `typer.testing.CliRunner`, create a todo, mark it done, and assert the DB state — ensuring the full stack works end-to-end without a human running it.

That test suite would also serve as living documentation of the edge cases described in Q3.
