"""
Database Service
Supabase (PostgreSQL + pgvector) integration for tasks, users, and habits
"""

from supabase import create_client, Client
from config import settings
from typing import Optional
import uuid


def get_supabase() -> Client:
    """Get Supabase client instance."""
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_KEY)


# ===== TASKS =====

async def get_tasks(user_id: str, completed: Optional[bool] = None) -> list:
    """Fetch all tasks for a user."""
    supabase = get_supabase()
    query = supabase.table("tasks").select("*, subtasks(*)").eq("user_id", user_id)

    if completed is not None:
        query = query.eq("completed", completed)

    result = query.order("created_at", desc=True).execute()
    return result.data or []


async def create_task(user_id: str, task_data: dict) -> dict:
    """Create a new task."""
    supabase = get_supabase()
    task = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "title": task_data["title"],
        "due_date": task_data.get("due_date"),
        "category": task_data.get("category", "General"),
        "priority": task_data.get("priority", "medium"),
        "completed": False,
        "cat_icon": task_data.get("cat_icon", "📌"),
    }
    result = supabase.table("tasks").insert(task).execute()
    created = result.data[0]

    # Insert subtasks if any
    subtasks = task_data.get("subtasks", [])
    if subtasks:
        subtask_rows = [
            {"task_id": created["id"], "title": s if isinstance(s, str) else s.get("title", s), "done": False}
            for s in subtasks
        ]
        supabase.table("subtasks").insert(subtask_rows).execute()

    return created


async def update_task(task_id: str, user_id: str, updates: dict) -> dict:
    """Update a task."""
    supabase = get_supabase()
    result = (
        supabase.table("tasks")
        .update(updates)
        .eq("id", task_id)
        .eq("user_id", user_id)
        .execute()
    )
    return result.data[0] if result.data else {}


async def delete_task(task_id: str, user_id: str) -> bool:
    """Delete a task and its subtasks."""
    supabase = get_supabase()
    supabase.table("subtasks").delete().eq("task_id", task_id).execute()
    result = (
        supabase.table("tasks")
        .delete()
        .eq("id", task_id)
        .eq("user_id", user_id)
        .execute()
    )
    return bool(result.data)


async def toggle_subtask(subtask_id: str, done: bool, user_id: str) -> dict:
    """Toggle a subtask completion with ownership check."""
    supabase = get_supabase()
    
    # 1. Verify ownership (subtask -> task -> user_id)
    # We can't easily join on update, so fetch first
    st_res = supabase.table("subtasks").select("task_id").eq("id", subtask_id).execute()
    if not st_res.data:
        return {}
    
    task_id = st_res.data[0]["task_id"]
    
    # Check if this task belongs to the user
    task_res = supabase.table("tasks").select("id").eq("id", task_id).eq("user_id", user_id).execute()
    if not task_res.data:
        return {}  # Not authorized or task doesn't exist for this user

    # 2. Update
    result = (
        supabase.table("subtasks")
        .update({"done": done})
        .eq("id", subtask_id)
        .execute()
    )
    return result.data[0] if result.data else {}


# ===== USER HABITS =====

async def get_user_habits(user_id: str) -> dict:
    """Get user's productivity habits by hour."""
    supabase = get_supabase()
    result = (
        supabase.table("user_habits")
        .select("*")
        .eq("user_id", user_id)
        .execute()
    )
    habits = result.data or []
    return {h["hour_of_day"]: h["avg_completion_rate"] for h in habits}


async def update_user_habits(user_id: str, hour: int, completed: bool):
    """Update user habit data when a task is completed."""
    supabase = get_supabase()
    existing = (
        supabase.table("user_habits")
        .select("*")
        .eq("user_id", user_id)
        .eq("hour_of_day", hour)
        .execute()
    )

    if existing.data:
        current = existing.data[0]
        new_rate = (current["avg_completion_rate"] * 0.9) + (1.0 if completed else 0.0) * 0.1
        supabase.table("user_habits").update({"avg_completion_rate": new_rate}).eq("id", current["id"]).execute()
    else:
        supabase.table("user_habits").insert({
            "user_id": user_id,
            "hour_of_day": hour,
            "avg_completion_rate": 1.0 if completed else 0.0,
        }).execute()


# ===== ANALYTICS =====

async def get_task_analytics(user_id: str) -> dict:
    """Get analytics data for a user."""
    supabase = get_supabase()

    all_tasks = supabase.table("tasks").select("*").eq("user_id", user_id).execute().data or []

    total = len(all_tasks)
    completed = sum(1 for t in all_tasks if t.get("completed"))
    by_category = {}
    by_priority = {"high": 0, "medium": 0, "low": 0}

    for t in all_tasks:
        cat = t.get("category", "General")
        by_category[cat] = by_category.get(cat, 0) + 1
        pri = t.get("priority", "medium")
        if pri in by_priority:
            by_priority[pri] += 1

    return {
        "total": total,
        "completed": completed,
        "completion_rate": round(completed / total * 100, 1) if total > 0 else 0,
        "by_category": by_category,
        "by_priority": by_priority,
    }
