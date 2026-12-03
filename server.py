"""Task tracker MCP server (FastMCP + SQLite).

Demonstrates read and write tools, parameterized SQL queries, and user confirmation via
elicitation. Mock data only; this demo has no authentication, so do not expose it publicly.
"""
import os
import sqlite3

from fastmcp import Context, FastMCP

# Path to the SQLite file. Create it first with `python setup_db.py`.
DB_PATH = os.getenv("TASKS_DB_PATH", "tasks.db")

mcp = FastMCP("Task Tracker MCP Server")


def get_connection():
    """Open a fresh database connection for each request."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # lets us access columns by name
    return conn


@mcp.tool
def list_tasks(status: str | None = None) -> list[dict]:
    """List all tasks, optionally filtered by status.

    Args:
        status: Optional filter - 'pending' or 'done'. Omit to see all tasks.
    """
    conn = get_connection()
    cursor = conn.cursor()

    if status:
        cursor.execute("SELECT * FROM tasks WHERE status = ?", (status,))
    else:
        cursor.execute("SELECT * FROM tasks")

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


# Asks the user to confirm through MCP elicitation before changing anything.
# Clients without elicitation support (Claude Desktop had none as of Aug 2026) return an
# error and nothing is modified: the tool fails closed.
@mcp.tool
async def update_priority(task_id: int, new_priority: str, ctx: Context) -> dict:
    """Update the priority of an existing task.

    Args:
        task_id: The ID of the task to update
        new_priority: New priority - 'low', 'medium', or 'high'
    """
    if new_priority not in ("low", "medium", "high"):
        raise ValueError(f"Invalid priority '{new_priority}'. Must be low, medium, or high.")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        raise ValueError(f"No task found with id {task_id}")

    result = await ctx.elicit(
        message=f"Change priority of '{existing['title']}' from {existing['priority']} to {new_priority}?",
        response_type=bool,
    )
    if result.action != "accept" or not result.data:
        conn.close()
        return {"status": "cancelled", "task_id": task_id}

    cursor.execute("UPDATE tasks SET priority = ? WHERE id = ?", (new_priority, task_id))
    conn.commit()
    conn.close()

    return {"id": task_id, "new_priority": new_priority, "status": "updated"}


@mcp.tool
def add_task(title: str, priority: str = "medium") -> dict:
    """Add a new task.

    Args:
        title: The task description
        priority: 'low', 'medium', or 'high' (default: medium)
    """
    if priority not in ("low", "medium", "high"):
        raise ValueError(f"Invalid priority '{priority}'. Must be low, medium, or high.")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO tasks (title, status, priority, created_date) VALUES (?, ?, ?, date('now'))",
        (title, "pending", priority)
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()

    return {"id": new_id, "title": title, "status": "pending", "priority": priority}


@mcp.tool
def mark_task_done(task_id: int) -> dict:
    """Mark a task as done.

    Args:
        task_id: The ID of the task to mark done
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        raise ValueError(f"No task found with id {task_id}")

    cursor.execute("UPDATE tasks SET status = 'done' WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()

    return {"id": task_id, "status": "done"}


# Asks the user to confirm through MCP elicitation before changing anything.
# Clients without elicitation support (Claude Desktop had none as of Aug 2026) return an
# error and nothing is modified: the tool fails closed.
@mcp.tool
async def delete_task(task_id: int, ctx: Context) -> dict:
    """Permanently delete a task.

    Args:
        task_id: The ID of the task to delete
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        raise ValueError(f"No task found with id {task_id}")

    result = await ctx.elicit(
        message=f"Permanently delete task '{existing['title']}' (id {task_id})? This cannot be undone.",
        response_type=bool,
    )
    if result.action != "accept" or not result.data:
        conn.close()
        return {"status": "cancelled", "task_id": task_id}

    cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()

    return {"deleted_id": task_id, "title": existing["title"], "status": "deleted"}


if __name__ == "__main__":
    # Default is stdio: the MCP client launches this script itself (safest for local use).
    # Set MCP_TRANSPORT=http to serve over the network, e.g. behind Caddy or nginx on a VPS.
    if os.getenv("MCP_TRANSPORT", "stdio") == "http":
        mcp.run(
            transport="http",
            host=os.getenv("MCP_HOST", "127.0.0.1"),
            port=int(os.getenv("MCP_PORT", "8001")),
        )
    else:
        mcp.run()
