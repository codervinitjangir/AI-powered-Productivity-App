"""
Agent Router — Agentic AI endpoint
POST /api/agent/run — AI decides which tool to call
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, List

from services import agent_service
from auth import get_current_user

router = APIRouter()


class AgentRequest(BaseModel):
    text: str
    conversation_history: Optional[List[dict]] = None
    access_token: Optional[str] = None  # Google OAuth token for calendar


@router.post("/run")
async def run_agent(
    request: AgentRequest,
    user_id: str = Depends(get_current_user),
):
    """
    Main agentic endpoint. The AI reads the user's message and autonomously
    decides which tool to call:

    - "Add buy milk task" → calls add_task tool
    - "Book a meeting tomorrow at 3pm" → calls create_calendar_event tool
    - "Show my pending tasks" → calls get_tasks tool
    - "Mark task abc123 as done" → calls complete_task tool

    Returns the agent's text reply + list of tool calls made.
    """
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    result = await agent_service.run_agent(
        text=request.text,
        user_id=user_id,
        conversation_history=request.conversation_history,
    )

    return {
        "input": request.text,
        "reply": result["reply"],
        "tool_calls": result["tool_calls"],
        "success": result["success"],
    }

