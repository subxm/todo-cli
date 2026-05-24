# ✅ TodoCLI — A Beautiful Persistent Task Manager

A polished command-line todo app built with Python, Typer, Rich, and SQLite.  
Create tasks, set priorities, track due dates, and never lose your data between sessions.

---

## 🚀 Quick Start (Fresh Machine)

### Prerequisites
- Python 3.10 or later
- pip

### 1 — Clone / download the project

```bash
git clone <your-repo-url>
cd todo-cli
```

### 2 — Create a virtual environment (recommended)

```bash
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows
.venv\Scripts\activate
```

### 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### 4 — Run it!

```bash
python main.py --help
```

That's it. The SQLite database (`todos.db`) is created automatically on first run — no setup needed.

---

## 📖 Commands

| Command | Description |
|---|---|
| `python main.py add` | Add a new todo (interactive prompts) |
| `python main.py list` | List pending todos |
| `python main.py list --all` | List all todos (including completed) |
| `python main.py list --priority high` | Filter by priority |
| `python main.py show <id>` | Show full details for one todo |
| `python main.py done <id>` | Toggle a todo between pending / completed |
| `python main.py update <id>` | Edit a todo (interactive or via flags) |
| `python main.py delete <id>` | Delete a todo (with confirmation) |
| `python main.py search <keyword>` | Search todos by keyword |
| `python main.py stats` | View a summary dashboard |

### Add a todo in one line (non-interactive)

```bash
python main.py add --title "Buy groceries" --priority high --due 2025-07-01
```

### Update specific fields

```bash
python main.py update 3 --priority low --due ""   # also clears the due date
```

---

## ✨ Features Beyond Basic CRUD

- **Priority levels** (High 🔴 / Medium 🟡 / Low 🟢) with colour-coded display
- **Due date tracking** with visual warnings:
  - ⚠ Red   → overdue (past due date, not yet done)
  - 📅 Yellow → due today
  - Cyan     → upcoming
- **Smart sort**: pending first, then by due date, then by priority
- **Search/filter** across title and description
- **Stats dashboard** — total, done, pending, overdue, due today
- **Graceful interactive prompts** — every command works with zero flags

---

## 🗂 Project Structure

```
todo-cli/
├── main.py          # CLI commands (Typer)
├── database.py      # SQLite persistence layer
├── display.py       # Rich rendering helpers
├── requirements.txt
├── README.md
├── ANSWERS.md
└── todos.db         # created automatically on first run
```

---

## 💾 Persistence

Data is stored in `todos.db` (SQLite) in the project directory.  
Close the terminal, restart your machine — your todos will still be there.
