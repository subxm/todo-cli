"""
main.py — TodoCLI entry point.

All commands are defined here using Typer.  Heavy lifting (SQL) lives in
database.py; pretty output lives in display.py.

Usage:
    python main.py --help
    python main.py add
    python main.py list
    python main.py show <id>
    python main.py done <id>
    python main.py update <id>
    python main.py delete <id>
    python main.py search <query>
    python main.py stats
"""

from __future__ import annotations

from typing import Optional

import typer
from rich.prompt import Prompt, Confirm
from rich.console import Console

import database as db
import display as ui

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = typer.Typer(
    name="todo",
    help="[bold cyan]TodoCLI[/bold cyan] — A beautiful, persistent task manager.",
    rich_markup_mode="rich",
    no_args_is_help=True,
    add_completion=False,
)

console = Console()

PRIORITY_CHOICES = ["high", "medium", "low"]


# ---------------------------------------------------------------------------
# Lifecycle hook: ensure DB exists before every command
# ---------------------------------------------------------------------------

@app.callback(invoke_without_command=True)
def startup(ctx: typer.Context) -> None:
    """Bootstrap the database on first run."""
    db.init_db()


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

@app.command("add", help="➕  Add a new todo.")
def add_todo(
    title: Optional[str] = typer.Option(
        None, "--title", "-t", help="Todo title (prompted if omitted)."
    ),
    description: Optional[str] = typer.Option(
        None, "--description", "-d", help="Optional description."
    ),
    priority: Optional[str] = typer.Option(
        None, "--priority", "-p",
        help="Priority: high / medium / low (prompted if omitted).",
    ),
    due_date: Optional[str] = typer.Option(
        None, "--due", help="Due date as YYYY-MM-DD (optional)."
    ),
) -> None:
    """
    Add a new todo.

    Run with no flags for a friendly interactive prompt.
    Pass all flags to create non-interactively (great for scripts).
    """
    console.print()

    # Determine if we're in fully interactive mode (no flags provided at all)
    interactive = title is None

    # ── Title ────────────────────────────────────────────────────────────────
    if title is None:
        title = Prompt.ask("[bold]Title[/bold]").strip()
    if not title:
        ui.error("Title cannot be empty.")
        raise typer.Exit(1)

    # ── Description ──────────────────────────────────────────────────────────
    if interactive and description is None:
        description = Prompt.ask(
            "[bold]Description[/bold] [dim](optional)[/dim]", default=""
        )
    if description is None:
        description = ""

    # ── Priority ─────────────────────────────────────────────────────────────
    if interactive and priority is None:
        priority = Prompt.ask(
            "[bold]Priority[/bold]",
            choices=PRIORITY_CHOICES,
            default="medium",
        )
    if priority is None:
        priority = "medium"

    if priority not in PRIORITY_CHOICES:
        ui.error(f"Invalid priority '{priority}'. Choose: high / medium / low.")
        raise typer.Exit(1)

    # ── Due date ─────────────────────────────────────────────────────────────
    if interactive and due_date is None:
        raw = Prompt.ask(
            "[bold]Due date[/bold] [dim](YYYY-MM-DD, leave blank to skip)[/dim]",
            default="",
        ).strip()
        due_date = raw if raw else None
    # If --due was not given in non-interactive mode, leave as None (no due date)

    # ── Validate & persist ───────────────────────────────────────────────────
    try:
        row = db.create_todo(
            title=title,
            description=description,
            priority=priority,
            due_date=due_date or None,
        )
    except ValueError as exc:
        ui.error(str(exc))
        raise typer.Exit(1)

    console.print()
    ui.success(f"Todo [bold cyan]#{row['id']}[/bold cyan] created!")
    console.print()
    ui.render_todo_detail(row)


@app.command("list", help="📋  List todos (all, pending, or done).")
def list_todos(
    all_: bool = typer.Option(
        False, "--all", "-a", help="Show all todos including completed ones."
    ),
    done: bool = typer.Option(
        False, "--done", help="Show only completed todos."
    ),
    priority: Optional[str] = typer.Option(
        None, "--priority", "-p", help="Filter by priority: high / medium / low."
    ),
) -> None:
    console.print()

    if priority and priority not in PRIORITY_CHOICES:
        ui.error(f"Invalid priority '{priority}'. Choose: high / medium / low.")
        raise typer.Exit(1)

    if all_:
        filter_done = None
        title = "All Todos"
    elif done:
        filter_done = True
        title = "Completed Todos"
    else:
        filter_done = False
        title = "Pending Todos"

    if priority:
        title += f" — {priority.capitalize()} Priority"

    rows = db.list_todos(filter_done=filter_done, priority=priority)
    ui.render_todo_table(rows, title=title)
    console.print()


@app.command("show", help="🔍  Show full details of a single todo.")
def show_todo(
    todo_id: int = typer.Argument(..., help="ID of the todo to show."),
) -> None:
    console.print()
    row = db.get_todo_by_id(todo_id)
    if row is None:
        ui.error(f"No todo found with ID {todo_id}.")
        raise typer.Exit(1)
    ui.render_todo_detail(row)
    console.print()


@app.command("done", help="✅  Toggle a todo's completed status.")
def toggle_done(
    todo_id: int = typer.Argument(..., help="ID of the todo to toggle."),
) -> None:
    console.print()
    row = db.toggle_done(todo_id)
    if row is None:
        ui.error(f"No todo found with ID {todo_id}.")
        raise typer.Exit(1)

    status = "completed ✅" if row["done"] else "marked as pending ⏳"
    ui.success(f"Todo [bold cyan]#{todo_id}[/bold cyan] {status}.")
    console.print()


@app.command("update", help="✏️   Update a todo's fields.")
def update_todo(
    todo_id: int = typer.Argument(..., help="ID of the todo to update."),
    title: Optional[str] = typer.Option(None, "--title", "-t"),
    description: Optional[str] = typer.Option(None, "--description", "-d"),
    priority: Optional[str] = typer.Option(
        None, "--priority", "-p", help="high / medium / low"
    ),
    due_date: Optional[str] = typer.Option(
        None, "--due",
        help="New due date (YYYY-MM-DD). Pass empty string to clear.",
    ),
) -> None:
    console.print()

    existing = db.get_todo_by_id(todo_id)
    if existing is None:
        ui.error(f"No todo found with ID {todo_id}.")
        raise typer.Exit(1)

    # If user passed nothing via flags, go interactive.
    if all(v is None for v in [title, description, priority, due_date]):
        ui.info("Leave a field blank to keep its current value.")
        console.print()

        new_title = Prompt.ask(
            f"[bold]Title[/bold] [dim](current: {existing['title']})[/dim]",
            default="",
        ).strip()
        title = new_title if new_title else None

        new_desc = Prompt.ask(
            f"[bold]Description[/bold] [dim](current: {existing['description'] or '—'})[/dim]",
            default="",
        ).strip()
        description = new_desc if new_desc else None

        new_prio = Prompt.ask(
            f"[bold]Priority[/bold] [dim](current: {existing['priority']})[/dim]",
            choices=["high", "medium", "low", ""],
            default="",
        ).strip()
        priority = new_prio if new_prio else None

        new_due = Prompt.ask(
            f"[bold]Due date[/bold] [dim](current: {existing['due_date'] or '—'}, '' to clear)[/dim]",
            default="SKIP",
        ).strip()
        if new_due == "SKIP":
            due_date = None
        else:
            due_date = new_due   # "" is a valid "clear" signal

    if priority and priority not in PRIORITY_CHOICES:
        ui.error(f"Invalid priority '{priority}'. Choose: high / medium / low.")
        raise typer.Exit(1)

    try:
        updated = db.update_todo(
            todo_id,
            title=title,
            description=description,
            priority=priority,
            due_date=due_date,
        )
    except ValueError as exc:
        ui.error(str(exc))
        raise typer.Exit(1)

    ui.success(f"Todo [bold cyan]#{todo_id}[/bold cyan] updated.")
    console.print()
    ui.render_todo_detail(updated)
    console.print()


@app.command("delete", help="🗑️   Delete a todo permanently.")
def delete_todo(
    todo_id: int = typer.Argument(..., help="ID of the todo to delete."),
    force: bool = typer.Option(
        False, "--force", "-f", help="Skip confirmation prompt."
    ),
) -> None:
    console.print()

    existing = db.get_todo_by_id(todo_id)
    if existing is None:
        ui.error(f"No todo found with ID {todo_id}.")
        raise typer.Exit(1)

    if not force:
        ui.render_todo_detail(existing)
        confirmed = Confirm.ask(
            f"\n[bold red]Delete todo #{todo_id}?[/bold red]", default=False
        )
        if not confirmed:
            ui.info("Delete cancelled.")
            raise typer.Exit(0)

    deleted = db.delete_todo(todo_id)
    if deleted:
        ui.success(f"Todo [bold cyan]#{todo_id}[/bold cyan] deleted.")
    else:
        ui.error("Delete failed unexpectedly.")
    console.print()


@app.command("search", help="🔎  Search todos by keyword.")
def search_todos(
    query: str = typer.Argument(..., help="Keyword to search in title and description."),
    all_: bool = typer.Option(
        False, "--all", "-a", help="Include completed todos in results."
    ),
) -> None:
    console.print()
    filter_done = None if all_ else False
    rows = db.list_todos(filter_done=filter_done, search=query)
    title = f'Search results for "{query}"'
    ui.render_todo_table(rows, title=title)
    console.print()


@app.command("stats", help="📊  Show a quick summary dashboard.")
def stats() -> None:
    console.print()
    data = db.get_stats()
    console.print("[bold cyan]  📊 Dashboard[/bold cyan]")
    console.print()
    ui.render_stats(data)
    console.print()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app()
