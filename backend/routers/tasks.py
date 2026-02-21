"""
Tasks Router — CRUD endpoints for task management
"""

from fastapi import APIRouter, HTTPException, Query, Depends, BackgroundTasks

from services import database_service, memory_service
from auth import get_current_user

router = APIRouter()

# ... (schemas)

@router.post("/", status_code=201)
async def create_task(
    task: TaskCreate,
    background_tasks: BackgroundTasks,
    user_id: str = Depends(get_current_user),
):
    """Create a new task."""
    task_data = task.model_dump()
    if task_data.get("due_date"):
        task_data["due_date"] = task_data["due_date"].isoformat()

    created = await database_service.create_task(user_id, task_data)
    
    # Active AI Memory: Embed immediately in background
    task_text = f"{created['title']} {created.get('category', '')} {created.get('priority', '')}"
    background_tasks.add_task(memory_service.embed_and_store_task, created['id'], task_text, user_id)
    
    return {"task": created, "message": "Task created successfully"}


@router.put("/{task_id}")
async def update_task(
    task_id: str,
    updates: TaskUpdate,
    user_id: str = Depends(get_current_user),
):
    """Update a task (title, due_date, priority, completed, etc.)."""
    update_data = {k: v for k, v in updates.model_dump().items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")

    if "due_date" in update_data and update_data["due_date"]:
        update_data["due_date"] = update_data["due_date"].isoformat()

    updated = await database_service.update_task(task_id, user_id, update_data)
    if not updated:
        raise HTTPException(status_code=404, detail="Task not found")

    # Update user habits when task is completed
    if updates.completed is True:
        hour = datetime.now().hour
        await database_service.update_user_habits(user_id, hour, completed=True)

    return {"task": updated, "message": "Task updated"}


@router.delete("/{task_id}")
async def delete_task(
    task_id: str,
    user_id: str = Depends(get_current_user),
):
    """Delete a task and all its subtasks."""
    success = await database_service.delete_task(task_id, user_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"message": "Task deleted successfully"}


@router.put("/{task_id}/complete")
async def complete_task(
    task_id: str,
    user_id: str = Depends(get_current_user),
):
    """Mark a task as completed."""
    updated = await database_service.update_task(task_id, user_id, {"completed": True})
    hour = datetime.now().hour
    await database_service.update_user_habits(user_id, hour, completed=True)
    return {"task": updated, "message": "Task marked as complete 🎉"}


@router.put("/subtasks/{subtask_id}")
async def toggle_subtask(
    subtask_id: str, 
    done: bool = Query(...),
    user_id: str = Depends(get_current_user),
):
    """Toggle a subtask's completion status."""
    updated = await database_service.toggle_subtask(subtask_id, done, user_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Subtask not found or access denied")
    return {"subtask": updated}

