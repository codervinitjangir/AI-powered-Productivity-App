"""
Analytics Router — Task stats, productivity trends, habit data, and weekly coaching
"""

from fastapi import APIRouter, Depends
from services import database_service, gemini_service, memory_service
from auth import get_current_user

router = APIRouter()


@router.get("/summary")
async def get_analytics_summary(user_id: str = Depends(get_current_user)):
    """
    Get overall task analytics: totals, completion rate, by category/priority.
    """
    analytics = await database_service.get_task_analytics(user_id)
    return analytics


@router.get("/habits")
async def get_habits(user_id: str = Depends(get_current_user)):
    """
    Get user's productivity habits by hour of day.
    Returns a dict: {hour: completion_rate}
    """
    habits = await database_service.get_user_habits(user_id)
    return {"habits": habits, "peak_hour": max(habits, key=habits.get) if habits else None}


@router.get("/suggestions")
async def get_ai_suggestions(user_id: str = Depends(get_current_user)):
    """
    Get AI-powered productivity suggestions based on tasks and habits.
    """
    tasks = await database_service.get_tasks(user_id)
    habits = await database_service.get_user_habits(user_id)
    suggestions = await gemini_service.get_smart_suggestions(tasks, habits)
    return {"suggestions": suggestions}


@router.get("/weekly-review")
async def get_weekly_review(user_id: str = Depends(get_current_user)):
    """
    Generate a personalized AI weekly performance review.

    Analyzes last 7 days of tasks + habit patterns and returns:
    - Overall productivity score (0-100)
    - Summary narrative
    - Strengths (what went well)
    - Areas for improvement
    - Actionable recommendation for next week

    Example output:
    "Last week aapne 80% tasks subah 10 baje se pehle khatam kiye,
     but evening mein speed slow ho jati hai. Schedule hard tasks in the morning!"
    """
    review = await memory_service.generate_weekly_review(user_id)
    return review

