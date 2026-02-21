"""
Gemini AI Service
Handles NLP parsing, contextual intent routing, and AI task planning using Google Gemini 1.5 Pro
"""

import json
import re
from typing import Optional
import google.generativeai as genai
from config import settings


# Configure Gemini
genai.configure(api_key=settings.GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-1.5-pro")
embedding_model = "models/text-embedding-004"  # 768-dim, used in Phase 3


async def parse_task_nlp(text: str) -> dict:
    """
    Use Gemini to extract structured task data from natural language input.
    Supports Hindi, English, and Hinglish.
    """
    prompt = f"""You are an AI task parser for a smart task manager app.

Extract structured task information from this user input: "{text}"

The user might write in Hindi, English, or Hinglish (mix of both).

Return ONLY a valid JSON object with these fields:
{{
  "title": "clean, concise task title in English",
  "due_date": "ISO 8601 datetime string or null (e.g. 2026-02-19T10:00:00)",
  "category": "one of: Work, Fitness, Shopping, Travel, Learning, Personal, Health, Creative, General",
  "priority": "one of: high, medium, low",
  "is_complex_goal": true or false,
  "subtasks": ["step 1", "step 2"] // only if is_complex_goal is true, else empty array,
  "detected_language": "hindi/english/hinglish",
  "confidence": 0.0 to 1.0
}}

Priority rules:
- high: urgent, important, critical, asap, jaldi, zaruri
- low: later, eventually, someday, baad mein, kab bhi
- medium: everything else

Complex goal examples: "plan a trip", "start a blog", "learn guitar", "launch a startup"
Simple task examples: "buy milk", "call mom", "gym at 9am"

Current date context: 2026-02-18 (Wednesday)
"kal" means tomorrow (2026-02-19)
"aaj" means today (2026-02-18)
"subah" means morning (assume 9 AM if no time given)
"sham" means evening (assume 6 PM if no time given)
"raat" means night (assume 9 PM if no time given)

Return ONLY the JSON, no explanation."""

    try:
        response = model.generate_content(prompt)
        raw = response.text.strip()

        # Extract JSON from response (handle markdown code blocks)
        json_match = re.search(r'\{.*\}', raw, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())

        return json.loads(raw)

    except Exception as e:
        # Fallback to basic parsing if Gemini fails
        return {
            "title": text,
            "due_date": None,
            "category": "General",
            "priority": "medium",
            "is_complex_goal": False,
            "subtasks": [],
            "detected_language": "unknown",
            "confidence": 0.0,
            "error": str(e),
        }


async def generate_task_plan(goal: str) -> dict:
    """
    Use Gemini to generate a detailed, actionable plan for a vague goal.
    """
    prompt = f"""You are an expert life coach and project planner AI.

The user wants to achieve this goal: "{goal}"

Break this down into 5-8 specific, actionable steps. Each step should be concrete and achievable.

Return ONLY a valid JSON object:
{{
  "goal_title": "refined goal title",
  "description": "brief 1-sentence description of what this plan achieves",
  "estimated_duration": "e.g. 2 weeks, 1 month",
  "steps": [
    {{
      "step_number": 1,
      "title": "Step title",
      "description": "Detailed description of what to do",
      "estimated_time": "e.g. 2 hours, 1 day",
      "priority": "high/medium/low",
      "category": "Research/Action/Purchase/Communication/etc"
    }}
  ],
  "success_criteria": "How to know when the goal is achieved",
  "tips": ["tip 1", "tip 2"]
}}

Return ONLY the JSON, no explanation."""

    try:
        response = model.generate_content(prompt)
        raw = response.text.strip()

        json_match = re.search(r'\{.*\}', raw, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())

        return json.loads(raw)

    except Exception as e:
        return {
            "goal_title": goal,
            "description": f"Plan for: {goal}",
            "estimated_duration": "2-4 weeks",
            "steps": [
                {"step_number": 1, "title": "Define the goal clearly", "description": "Write down exactly what success looks like", "estimated_time": "1 hour", "priority": "high", "category": "Planning"},
                {"step_number": 2, "title": "Research and gather resources", "description": "Find tools, guides, and information needed", "estimated_time": "2-3 hours", "priority": "high", "category": "Research"},
                {"step_number": 3, "title": "Create an action plan", "description": "Break into weekly milestones", "estimated_time": "1 hour", "priority": "medium", "category": "Planning"},
                {"step_number": 4, "title": "Take the first action", "description": "Start with the smallest possible step", "estimated_time": "30 minutes", "priority": "high", "category": "Action"},
                {"step_number": 5, "title": "Track and review progress", "description": "Weekly check-in on milestones", "estimated_time": "30 min/week", "priority": "medium", "category": "Review"},
            ],
            "success_criteria": f"{goal} is fully completed",
            "tips": ["Start small and build momentum", "Track progress daily"],
            "error": str(e),
        }


async def get_smart_suggestions(tasks: list, user_habits: dict) -> list:
    """
    Use Gemini to generate personalized AI suggestions based on tasks and habits.
    """
    task_summary = "\n".join([
        f"- {t.get('title')} (priority: {t.get('priority')}, due: {t.get('due_date', 'no date')}, done: {t.get('completed')})"
        for t in tasks[:10]
    ])

    prompt = f"""You are a smart productivity AI assistant.

Current user tasks:
{task_summary}

User habits (completion rate by hour):
{user_habits}

Generate 3-5 personalized, actionable suggestions. Be specific and helpful.

Return ONLY a valid JSON array:
[
  {{
    "type": "reschedule|energy|reminder|priority|habit",
    "icon": "emoji",
    "message": "specific, helpful suggestion",
    "action": "optional action label e.g. 'Reschedule Now'"
  }}
]

Return ONLY the JSON array, no explanation."""

    try:
        response = model.generate_content(prompt)
        raw = response.text.strip()

        json_match = re.search(r'\[.*\]', raw, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())

        return json.loads(raw)

    except Exception:
        return [
            {"type": "energy", "icon": "⚡", "message": "Your focus peaks in the morning. Schedule deep work before noon.", "action": None},
            {"type": "reminder", "icon": "📍", "message": "You have 3 pending high-priority tasks today.", "action": "View Tasks"},
        ]


async def parse_contextual_intent(text: str) -> dict:
    """
    Classify user input into one of:
      - add_task     → structured task data to add
      - filter       → apply a filter/category/priority in the UI
      - navigate     → switch to a section (calendar, focus, analytics, planner)
      - search       → search tasks by keyword
      - unknown      → fallback, treat as add_task

    Supports Hindi, English, Hinglish.
    """
    prompt = f"""You are an AI assistant for a task manager app. Classify the user's intent.

User input: "{text}"

Possible intents:
1. add_task    — User wants to add one or more tasks
2. filter      — User wants to filter/view tasks by category, priority, or status
3. navigate    — User wants to go to a section (calendar, focus mode, analytics, AI planner)
4. search      — User wants to search for specific tasks
5. unknown     — Cannot determine intent

Examples:
- "Kal subah gym 9 baje" → add_task
- "Jaldi mein hu, grocery list dikhao" → filter (category: Shopping, priority: high)
- "Mujhe aaj ki pending tasks dikhao" → filter (completed: false)
- "Calendar kholo" → navigate (section: calendar)
- "Focus mode start karo" → navigate (section: focus)
- "Gym tasks dhundo" → search (query: gym)
- "High priority tasks dikhao" → filter (priority: high)

Return ONLY valid JSON:
{{
  "intent": "add_task|filter|navigate|search|unknown",
  "confidence": 0.0-1.0,
  "data": {{
    // For add_task: same as parse_task_nlp output
    // For filter: {{"category": "Shopping|Work|...", "priority": "high|medium|low", "completed": true|false|null}}
    // For navigate: {{"section": "calendar|focus|analytics|planner|dashboard"}}
    // For search: {{"query": "keyword"}}
    // For unknown: {{}}
  }},
  "reply": "Short friendly reply to show user (in same language as input)"
}}

Return ONLY the JSON."""

    try:
        response = model.generate_content(prompt)
        raw = response.text.strip()
        json_match = re.search(r'\{{.*\}}', raw, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
        else:
            result = json.loads(raw)

        # If intent is add_task but data is empty, do a full NLP parse
        if result.get("intent") == "add_task" and not result.get("data", {}).get("title"):
            task_data = await parse_task_nlp(text)
            result["data"] = task_data

        return result

    except Exception as e:
        # Fallback: treat as add_task
        task_data = await parse_task_nlp(text)
        return {
            "intent": "add_task",
            "confidence": 0.5,
            "data": task_data,
            "reply": "Task added!",
            "error": str(e),
        }


async def embed_text(text: str) -> list:
    """
    Generate a 768-dim embedding vector for a text string.
    Used by Phase 3 RAG memory.
    """
    try:
        result = genai.embed_content(
            model=embedding_model,
            content=text,
            task_type="retrieval_document",
        )
        return result["embedding"]
    except Exception:
        return []
