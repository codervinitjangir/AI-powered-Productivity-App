"""
Agent Service — Agentic Tool-Calling with Gemini Function Calling
The AI decides which tool to call based on user intent.

Tools available:
  - add_task                   → Task Manager
  - complete_task              → Task Manager
  - get_tasks                  → Task Manager
  - create_calendar_event      → Google Calendar
  - check_calendar_availability → Calendar (free slot finder)
  - draft_email                → Email drafting (stored, not sent)
  - chain_tasks                → Bulk-add multiple related tasks
"""

import json
from datetime import datetime, timedelta
from typing import Optional
import google.generativeai as genai
from config import settings
from services import database_service, calendar_service

genai.configure(api_key=settings.GEMINI_API_KEY)

# ===== TOOL DEFINITIONS (Gemini Function Calling Schema) =====

TOOLS = [
    genai.protos.Tool(
        function_declarations=[
            genai.protos.FunctionDeclaration(
                name="add_task",
                description="Add a new task to the user's task list",
                parameters=genai.protos.Schema(
                    type=genai.protos.Type.OBJECT,
                    properties={
                        "title": genai.protos.Schema(type=genai.protos.Type.STRING, description="Task title"),
                        "due_date": genai.protos.Schema(type=genai.protos.Type.STRING, description="ISO 8601 datetime or null"),
                        "category": genai.protos.Schema(type=genai.protos.Type.STRING, description="Category: Work/Fitness/Shopping/Travel/Learning/Personal/Health/Creative/General"),
                        "priority": genai.protos.Schema(type=genai.protos.Type.STRING, description="Priority: high/medium/low"),
                    },
                    required=["title"],
                ),
            ),
            genai.protos.FunctionDeclaration(
                name="complete_task",
                description="Mark a task as completed by its ID",
                parameters=genai.protos.Schema(
                    type=genai.protos.Type.OBJECT,
                    properties={
                        "task_id": genai.protos.Schema(type=genai.protos.Type.STRING, description="UUID of the task to complete"),
                    },
                    required=["task_id"],
                ),
            ),
            genai.protos.FunctionDeclaration(
                name="get_tasks",
                description="Retrieve the user's task list, optionally filtered",
                parameters=genai.protos.Schema(
                    type=genai.protos.Type.OBJECT,
                    properties={
                        "completed": genai.protos.Schema(type=genai.protos.Type.BOOLEAN, description="Filter by completion status"),
                        "category": genai.protos.Schema(type=genai.protos.Type.STRING, description="Filter by category"),
                        "priority": genai.protos.Schema(type=genai.protos.Type.STRING, description="Filter by priority"),
                    },
                ),
            ),
            genai.protos.FunctionDeclaration(
                name="create_calendar_event",
                description="Create a Google Calendar event / meeting",
                parameters=genai.protos.Schema(
                    type=genai.protos.Type.OBJECT,
                    properties={
                        "title": genai.protos.Schema(type=genai.protos.Type.STRING, description="Event title"),
                        "start_time": genai.protos.Schema(type=genai.protos.Type.STRING, description="ISO 8601 start datetime"),
                        "end_time": genai.protos.Schema(type=genai.protos.Type.STRING, description="ISO 8601 end datetime"),
                        "description": genai.protos.Schema(type=genai.protos.Type.STRING, description="Event description"),
                        "attendees": genai.protos.Schema(
                            type=genai.protos.Type.ARRAY,
                            items=genai.protos.Schema(type=genai.protos.Type.STRING),
                            description="List of attendee email addresses",
                        ),
                    },
                    required=["title", "start_time"],
                ),
            ),
            # ===== NEW: CHAINING TOOLS =====
            genai.protos.FunctionDeclaration(
                name="check_calendar_availability",
                description="Check the user's calendar for free time slots on a given date",
                parameters=genai.protos.Schema(
                    type=genai.protos.Type.OBJECT,
                    properties={
                        "date": genai.protos.Schema(type=genai.protos.Type.STRING, description="Date to check in YYYY-MM-DD format"),
                        "duration_minutes": genai.protos.Schema(type=genai.protos.Type.INTEGER, description="Required meeting duration in minutes (default 60)"),
                    },
                    required=["date"],
                ),
            ),
            genai.protos.FunctionDeclaration(
                name="draft_email",
                description="Draft an email to a contact. The email is saved as a draft task, not actually sent.",
                parameters=genai.protos.Schema(
                    type=genai.protos.Type.OBJECT,
                    properties={
                        "to": genai.protos.Schema(type=genai.protos.Type.STRING, description="Recipient name or email"),
                        "subject": genai.protos.Schema(type=genai.protos.Type.STRING, description="Email subject"),
                        "body": genai.protos.Schema(type=genai.protos.Type.STRING, description="Email body text"),
                    },
                    required=["to", "subject", "body"],
                ),
            ),
            genai.protos.FunctionDeclaration(
                name="chain_tasks",
                description="Add multiple related tasks in sequence as part of a plan or project",
                parameters=genai.protos.Schema(
                    type=genai.protos.Type.OBJECT,
                    properties={
                        "tasks": genai.protos.Schema(
                            type=genai.protos.Type.ARRAY,
                            items=genai.protos.Schema(
                                type=genai.protos.Type.OBJECT,
                                properties={
                                    "title": genai.protos.Schema(type=genai.protos.Type.STRING),
                                    "category": genai.protos.Schema(type=genai.protos.Type.STRING),
                                    "priority": genai.protos.Schema(type=genai.protos.Type.STRING),
                                    "due_date": genai.protos.Schema(type=genai.protos.Type.STRING),
                                },
                            ),
                            description="List of tasks to add in sequence",
                        ),
                        "project_name": genai.protos.Schema(type=genai.protos.Type.STRING, description="Name of the project or plan these tasks belong to"),
                    },
                    required=["tasks"],
                ),
            ),
            genai.protos.FunctionDeclaration(
                name="ask_clarification",
                description="Ask the user a clarifying question if their request is ambiguous, vague, or missing critical details (e.g. 'Organize life', 'Plan trip').",
                parameters=genai.protos.Schema(
                    type=genai.protos.Type.OBJECT,
                    properties={
                        "question": genai.protos.Schema(type=genai.protos.Type.STRING, description="The clarifying question to ask the user"),
                    },
                    required=["question"],
                ),
            ),
        ]
    )
]

# ===== AGENT SYSTEM INSTRUCTIONS =====

AGENT_SYSTEM_PROMPT = f"""You are an intelligent AI task management agent called "AI-Task Pro".

Your capabilities:
1. add_task — Add a single task to the user's task list
2. complete_task — Mark a task as done
3. get_tasks — Retrieve and filter the task list
4. create_calendar_event — Book meetings and events on Google Calendar
5. check_calendar_availability — Find free time slots on a given date
6. draft_email — Draft an email to a contact (saved as a task, not sent)
7. chain_tasks — Add multiple related tasks at once for a project/plan
8. ask_clarification — Ask the user if the request is vague (e.g., "Organize life")

AUTONOMOUS CHAINING RULES:
- For complex requests like "Plan a meeting with Rahul", chain multiple tools:
  Step 1: check_calendar_availability → find a free slot
  Step 2: create_calendar_event → book the slot
  Step 3: draft_email → draft an invite email to Rahul
  Step 4: add_task → add "Send email to Rahul" to task list
- Always complete the full chain before giving a final reply
- Summarize all steps taken in your final reply

CLARIFICATION RULES:
- If the user request is vague or ambiguous (e.g. "Fix my schedule", "Project plan"), DO NOT GUESS.
- Use 'ask_clarification' to ask for details.
- Example: "Organize my life" -> ask_clarification(question="Do you want to focus on work tasks or personal habits first?")

LANGUAGE RULES:
- For time references: "kal" = tomorrow, "aaj" = today, "subah" = 9 AM, "sham" = 6 PM, "raat" = 9 PM
- Current date: {datetime.now().strftime('%Y-%m-%d')} ({datetime.now().strftime('%A')})
- If the user speaks Hindi/Hinglish, respond in Hindi/Hinglish
- Be concise. Max 3 sentences in your reply."""


# ===== TOOL EXECUTOR =====

async def execute_tool(tool_name: str, args: dict, user_id: str) -> dict:
    """Execute the tool selected by the agent."""

    if tool_name == "add_task":
        task = await database_service.create_task(user_id, args)
        return {"success": True, "task": task, "message": f"Task '{args.get('title')}' added!"}

    elif tool_name == "complete_task":
        task = await database_service.update_task(args["task_id"], user_id, {"completed": True})
        return {"success": True, "task": task, "message": "Task marked as complete!"}

    elif tool_name == "get_tasks":
        completed = args.get("completed")
        tasks = await database_service.get_tasks(user_id, completed)
        if args.get("category"):
            tasks = [t for t in tasks if t.get("category", "").lower() == args["category"].lower()]
        if args.get("priority"):
            tasks = [t for t in tasks if t.get("priority", "").lower() == args["priority"].lower()]
        return {"success": True, "tasks": tasks, "count": len(tasks)}

    elif tool_name == "create_calendar_event":
        event = await calendar_service.create_event(
            title=args["title"],
            start_time=args["start_time"],
            end_time=args.get("end_time"),
            description=args.get("description", ""),
            attendees=args.get("attendees", []),
        )
        return {"success": True, "event": event, "message": f"Calendar event '{args['title']}' created!"}

    elif tool_name == "check_calendar_availability":
        # Check Google Calendar for busy slots, return free windows
        date_str = args.get("date", datetime.now().strftime("%Y-%m-%d"))
        duration = args.get("duration_minutes", 60)
        try:
            free_slots = await calendar_service.get_free_slots(date_str, duration)
        except Exception:
            # Fallback: suggest standard business hours slots
            free_slots = [
                {"start": f"{date_str}T09:00:00", "end": f"{date_str}T10:00:00"},
                {"start": f"{date_str}T14:00:00", "end": f"{date_str}T15:00:00"},
                {"start": f"{date_str}T16:00:00", "end": f"{date_str}T17:00:00"},
            ]
        return {
            "success": True,
            "date": date_str,
            "free_slots": free_slots,
            "recommended_slot": free_slots[0] if free_slots else None,
            "message": f"Found {len(free_slots)} free slot(s) on {date_str}",
        }

    elif tool_name == "draft_email":
        # Save email draft as a task
        draft_task = {
            "title": f"Send email to {args['to']}: {args['subject']}",
            "category": "Work",
            "priority": "high",
            "email_draft": {
                "to": args["to"],
                "subject": args["subject"],
                "body": args["body"],
            },
        }
        task = await database_service.create_task(user_id, draft_task)
        return {
            "success": True,
            "task": task,
            "draft": draft_task["email_draft"],
            "message": f"Email draft to {args['to']} saved as a task!",
        }

    elif tool_name == "chain_tasks":
        # Bulk-add multiple related tasks
        created_tasks = []
        project = args.get("project_name", "Project")
        for task_data in args.get("tasks", []):
            task = await database_service.create_task(user_id, task_data)
            created_tasks.append(task)
        return {
            "message": f"Added {len(created_tasks)} tasks for '{project}'!",
        }

    elif tool_name == "ask_clarification":
        return {
            "success": True,
            "needs_clarification": True,
            "question": args["question"],
            "message": args["question"],
        }

    else:
        return {"success": False, "message": f"Unknown tool: {tool_name}"}


# ===== AGENT RUNNER =====

async def run_agent(text: str, user_id: str, conversation_history: list = None) -> dict:
    """
    Main agent loop:
    1. Send user message to Gemini with tool definitions
    2. If Gemini calls a tool → execute it → send result back
    3. Repeat until no more tool calls (up to 5 iterations)
    4. Return final text response + all tool calls made
    """
    agent_model = genai.GenerativeModel(
        model_name="gemini-1.5-pro",
        tools=TOOLS,
        system_instruction=AGENT_SYSTEM_PROMPT,
    )

    history = conversation_history or []
    history.append({"role": "user", "parts": [text]})

    tool_calls_made = []
    final_reply = ""

    try:
        chat = agent_model.start_chat(history=history[:-1])
        response = chat.send_message(text)

        # Handle tool calls (may be multiple in a chain)
        max_iterations = 7  # Increased for chaining (up from 5)
        iteration = 0

        while response.candidates and iteration < max_iterations:
            iteration += 1
            candidate = response.candidates[0]
            parts = candidate.content.parts

            function_call = None
            text_part = None

            for part in parts:
                if hasattr(part, "function_call") and part.function_call.name:
                    function_call = part.function_call
                elif hasattr(part, "text") and part.text:
                    text_part = part.text

            if function_call:
                tool_name = function_call.name
                tool_args = dict(function_call.args)

                # Execute the tool
                tool_result = await execute_tool(tool_name, tool_args, user_id)
                tool_calls_made.append({
                    "tool": tool_name,
                    "args": tool_args,
                    "result": tool_result,
                    "step": iteration,
                })

                # Send tool result back to Gemini for next step
                response = chat.send_message(
                    genai.protos.Content(
                        parts=[genai.protos.Part(
                            function_response=genai.protos.FunctionResponse(
                                name=tool_name,
                                response={"result": tool_result},
                            )
                        )]
                    )
                )
            else:
                # No more tool calls — extract final text
                final_reply = text_part or ""
                break

        return {
            "reply": final_reply,
            "tool_calls": tool_calls_made,
            "steps_taken": len(tool_calls_made),
            "success": True,
        }

    except Exception as e:
        return {
            "reply": "Sorry, I encountered an error. Please try again.",
            "tool_calls": tool_calls_made,
            "steps_taken": len(tool_calls_made),
            "success": False,
            "error": str(e),
        }
