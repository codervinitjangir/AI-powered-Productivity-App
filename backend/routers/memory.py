"""
Memory Router — RAG-powered semantic search and habit insights
"""

from fastapi import APIRouter, Query, Depends
from services import memory_service
from auth import get_current_user

router = APIRouter()


@router.get("/insights")
async def get_insights(user_id: str = Depends(get_current_user)):
    """
    Get AI-powered personalized insights based on the user's task history.

    Examples:
    - "You skip Fitness tasks on Wednesdays — move gym to evening?"
    - "Your peak productivity is at 10 AM — schedule deep work then!"
    - "You complete only 30% of Shopping tasks — try setting reminders"
    """
    insights = await memory_service.generate_memory_insights(user_id)
    return {"insights": insights, "count": len(insights)}


@router.get("/search")
async def semantic_search(
    q: str = Query(..., description="Search query"),
    user_id: str = Depends(get_current_user),
    top_k: int = Query(5, ge=1, le=20),
):
    """
    Semantic search over the user's tasks using pgvector.
    Finds tasks by meaning, not just keyword match.

    Example: searching "exercise" finds "gym", "yoga", "morning run"
    """
    results = await memory_service.semantic_search(q, user_id, top_k)
    return {"query": q, "results": results, "count": len(results)}


@router.get("/habits")
async def get_habits(user_id: str = Depends(get_current_user)):
    """
    Get raw habit analysis data: category stats, day stats, patterns.
    """
    habits = await memory_service.analyze_habits(user_id)
    return habits

