"""
display.py — All Rich rendering helpers live here.

Keeping visuals separate from CLI logic means main.py stays readable,
and tweaking colours never risks breaking command logic.
"""

import sqlite3
from datetime import date
from typing import Optional

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.columns import Columns
from rich import box
from rich.style import Style

console = Console()

# ---------------------------------------------------------------------------
# Colour / style constants
# ---------------------------------------------------------------------------

PRIORITY_STYLES: dict[str, str] = {
    "high":   "bold red",
    "medium": "bold yellow",
    "low":    "bold green",
}

PRIORITY_ICONS: dict[str, str] = {
    "high":   "🔴",
    "medium": "🟡",
    "low":    "🟢",
}

DONE_ICON   = "✅"
PENDING_ICON = "⏳"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _due_date_text(due_str: Optional[str], done: bool) -> Text:
    """
    Return a coloured Text object for the due date cell.

    - Overdue & pending  → red bold
    - Due today & pending → yellow bold
    - Done               → grey strikethrough
    - No date            → dim dash
    """
    if not due_str:
        return Text("—", style="dim")

    due = date.fromisoformat(due_str)
    today = date.today()
    formatted = due.strftime("%d %b %Y")

    if done:
        return Text(formatted, style="dim strike")
    if due < today:
        return Text(f"⚠ {formatted}", style="bold red")
    if due == today:
        return Text(f"📅 {formatted}", style="bold yellow")
    return Text(formatted, style="cyan")


def _priority_text(priority: str) -> Text:
    icon  = PRIORITY_ICONS.get(priority, "")
    style = PRIORITY_STYLES.get(priority, "white")
    return Text(f"{icon} {priority.capitalize()}", style=style)


def _title_text(title: str, done: bool) -> Text:
    if done:
        return Text(title, style="dim strike")
    return Text(title, style="bold white")


# ---------------------------------------------------------------------------
# Public render functions
# ---------------------------------------------------------------------------

def render_todo_table(rows: list[sqlite3.Row], title: str = "Your Todos") -> None:
    """Render a full todo list as a Rich table."""
    if not rows:
        console.print(Panel(
            "[dim]No todos found. Add one with [bold]todo add[/bold]![/dim]",
            title=f"[bold]{title}[/bold]",
            border_style="blue",
        ))
        return

    table = Table(
        title=f"[bold cyan]{title}[/bold cyan]",
        box=box.ROUNDED,
        border_style="blue",
        header_style="bold magenta",
        show_lines=True,
        expand=True,
    )

    table.add_column("#",          justify="right",  style="dim",  width=4,  no_wrap=True)
    table.add_column("Status",     justify="center",               width=6,  no_wrap=True)
    table.add_column("Title",      justify="left",                 min_width=20)
    table.add_column("Priority",   justify="center",               width=12, no_wrap=True)
    table.add_column("Due Date",   justify="left",                 width=16, no_wrap=True)
    table.add_column("Description",justify="left",                 min_width=20)

    for row in rows:
        done   = bool(row["done"])
        status = Text(DONE_ICON if done else PENDING_ICON, justify="center")

        # Truncate long descriptions so the table stays compact.
        desc = row["description"] or "—"
        if len(desc) > 60:
            desc = desc[:57] + "..."
        desc_text = Text(desc, style="dim" if done else "white")

        table.add_row(
            str(row["id"]),
            status,
            _title_text(row["title"], done),
            _priority_text(row["priority"]),
            _due_date_text(row["due_date"], done),
            desc_text,
        )

    console.print(table)


def render_todo_detail(row: sqlite3.Row) -> None:
    """Render a single todo in a detailed panel."""
    done = bool(row["done"])
    status_line = f"{DONE_ICON} Completed" if done else f"{PENDING_ICON} Pending"

    lines = Text()
    lines.append(f"{'Title':12}: ", style="bold blue")
    lines.append(row["title"] + "\n", style="bold white" if not done else "dim strike")

    lines.append(f"{'Status':12}: ", style="bold blue")
    lines.append(status_line + "\n")

    lines.append(f"{'Priority':12}: ", style="bold blue")
    lines.append(_priority_text(row["priority"]))
    lines.append("\n")

    lines.append(f"{'Due Date':12}: ", style="bold blue")
    lines.append(_due_date_text(row["due_date"], done))
    lines.append("\n")

    lines.append(f"{'Created':12}: ", style="bold blue")
    lines.append(str(row["created_at"]) + "\n", style="dim")

    if row["description"]:
        lines.append(f"\n{'Description':12}:\n", style="bold blue")
        lines.append(row["description"], style="italic")

    console.print(Panel(
        lines,
        title=f"[bold cyan]Todo #{row['id']}[/bold cyan]",
        border_style="cyan",
        padding=(1, 2),
    ))


def render_stats(stats: dict) -> None:
    """Render a compact dashboard of aggregate stats."""
    items = [
        Panel(f"[bold white]{stats['total']}[/bold white]\n[dim]Total[/dim]",
              border_style="blue",   expand=True),
        Panel(f"[bold green]{stats['done']}[/bold green]\n[dim]Done[/dim]",
              border_style="green",  expand=True),
        Panel(f"[bold yellow]{stats['pending']}[/bold yellow]\n[dim]Pending[/dim]",
              border_style="yellow", expand=True),
        Panel(f"[bold red]{stats['overdue']}[/bold red]\n[dim]Overdue[/dim]",
              border_style="red",    expand=True),
        Panel(f"[bold magenta]{stats['due_today']}[/bold magenta]\n[dim]Due Today[/dim]",
              border_style="magenta", expand=True),
    ]
    console.print(Columns(items, equal=True, expand=True))


def success(msg: str) -> None:
    console.print(f"[bold green]✔[/bold green]  {msg}")


def error(msg: str) -> None:
    console.print(f"[bold red]✘[/bold red]  {msg}")


def info(msg: str) -> None:
    console.print(f"[bold blue]ℹ[/bold blue]  {msg}")
