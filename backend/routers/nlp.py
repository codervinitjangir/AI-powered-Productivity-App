"""
NLP Router — Natural language task parsing, contextual intent routing, and AI planning
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List

from services import gemini_service

router = APIRouter()


class NLPParseRequest(BaseModel):
    text: str
    user_id: Optional[str] = None


class ContextualRequest(BaseModel):
    text: str
    user_id: Optional[str] = None


class PlanRequest(BaseModel):
    goal: str
    user_id: Optional[str] = None


class SuggestionsRequest(BaseModel):
    tasks: List[dict] = []
    user_habits: dict = {}


@router.post("/parse")
async def parse_task(request: NLPParseRequest):
    """
    Parse natural language input (Hindi/English/Hinglish) into structured task data.

    Example input: "Kal subah 10 baje gym jana hai aur raste mein milk lena hai"
    Returns: time, category, priority, subtasks extracted by Gemini
    """
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    result = await gemini_service.parse_task_nlp(request.text)
    return {
        "input": request.text,
        "parsed": result,
        "success": True,
    }


@router.post("/contextual")
async def contextual_intent(request: ContextualRequest):
    """
    Classify user input into an intent and return structured action data.

    Intents:
    - add_task  → structured task to add to the list
    - filter    → apply category/priority/status filter in the UI
    - navigate  → switch to a section (calendar, focus, analytics, planner)
    - search    → search tasks by keyword
    - unknown   → fallback, treated as add_task

    Example inputs:
    - "Jaldi mein hu, grocery list dikhao" → filter (Shopping, high priority)
    - "Calendar kholo" → navigate (section: calendar)
    - "Gym tasks dhundo" → search (query: gym)
    - "Kal subah gym 9 baje" → add_task
    """
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    result = await gemini_service.parse_contextual_intent(request.text)
    return {
        "input": request.text,
        "intent": result.get("intent", "unknown"),
        "confidence": result.get("confidence", 0.0),
        "data": result.get("data", {}),
        "reply": result.get("reply", ""),
        "success": True,
    }


@router.post("/plan")
async def generate_plan(request: PlanRequest):
    """
    Generate a detailed AI plan for a vague goal.

    Example: "Plan a trip to Goa" → 6 actionable steps with timelines
    """
    if not request.goal.strip():
        raise HTTPException(status_code=400, detail="Goal cannot be empty")

    plan = await gemini_service.generate_task_plan(request.goal)
    return {
        "goal": request.goal,
        "plan": plan,
        "success": True,
    }


@router.post("/suggestions")
async def get_suggestions(request: SuggestionsRequest):
    """
    Get personalized AI suggestions based on current tasks and user habits.
    """
    suggestions = await gemini_service.get_smart_suggestions(
        request.tasks, request.user_habits
    )
    return {"suggestions": suggestions}
