"""Create tasks.db with a few mock tasks. Safe to re-run only on a fresh folder (it inserts rows each time)."""
import sqlite3

conn = sqlite3.connect("tasks.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    status TEXT NOT NULL,
    priority TEXT NOT NULL,
    created_date TEXT NOT NULL
)
""")

mock_tasks = [
    ("Set up FastMCP server", "done", "high", "2026-08-15"),
    ("Learn OAuth flow", "done", "high", "2026-08-19"),
    ("Write documentation", "pending", "medium", "2026-08-20"),
    ("Deploy to VPS", "pending", "high", "2026-08-21"),
    ("Add unit tests", "pending", "low", "2026-08-21"),
]

cursor.executemany(
    "INSERT INTO tasks (title, status, priority, created_date) VALUES (?, ?, ?, ?)",
    mock_tasks
)

conn.commit()
conn.close()
print("Database created: tasks.db")
