"""
Memory Service — RAG Long-term Memory
Stores task embeddings in pgvector and analyzes user habits for personalized insights.
"""

import json
import re
from datetime import datetime, timedelta
from collections import defaultdict
from typing import Optional

import google.generativeai as genai
from supabase import create_client
from config import settings

genai.configure(api_key=settings.GEMINI_API_KEY)
EMBEDDING_MODEL = "models/text-embedding-004"


def get_supabase():
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_KEY)


# ===== EMBEDDING STORAGE =====

async def embed_and_store_task(task_id: str, task_text: str, user_id: str) -> bool:
    """
    Generate a 768-dim embedding for a task and store it in pgvector.
    Called after task creation. Enforces user_id for security.
    """
    try:
        result = genai.embed_content(
            model=EMBEDDING_MODEL,
            content=task_text,
            task_type="retrieval_document",
        )
        vector = result["embedding"]

        supabase = get_supabase()
        supabase.table("tasks").update({"embedding": vector}).eq("id", task_id).eq("user_id", user_id).execute()
        return True
    except Exception:
        return False


async def semantic_search(query: str, user_id: str, top_k: int = 5) -> list:
    """
    Search tasks semantically using pgvector cosine similarity.
    Returns the top_k most similar tasks to the query.
    """
    try:
        # Embed the query
        result = genai.embed_content(
            model=EMBEDDING_MODEL,
            content=query,
            task_type="retrieval_query",
        )
        query_vector = result["embedding"]

        supabase = get_supabase()
        # Use pgvector's <=> (cosine distance) operator via RPC
        response = supabase.rpc(
            "match_tasks",
            {
                "query_embedding": query_vector,
                "match_user_id": user_id,
                "match_count": top_k,
            },
        ).execute()

        return response.data or []

    except Exception as e:
        # Fallback: text search
        supabase = get_supabase()
        result = (
            supabase.table("tasks")
            .select("*")
            .eq("user_id", user_id)
            .ilike("title", f"%{query}%")
            .limit(top_k)
            .execute()
        )
        return result.data or []


# ===== HABIT ANALYSIS =====

async def analyze_habits(user_id: str) -> dict:
    """
    Analyze user's task completion patterns:
    - Which categories are frequently skipped
    - Which days/hours have lowest completion rates
    - Streaks and consistency
    """
    supabase = get_supabase()
    tasks = supabase.table("tasks").select("*").eq("user_id", user_id).execute().data or []

    if not tasks:
        return {"patterns": [], "total_analyzed": 0}

    # Group by category
    category_stats = defaultdict(lambda: {"total": 0, "completed": 0})
    day_stats = defaultdict(lambda: {"total": 0, "completed": 0})
    hour_stats = defaultdict(lambda: {"total": 0, "completed": 0})

    for task in tasks:
        cat = task.get("category", "General")
        category_stats[cat]["total"] += 1
        if task.get("completed"):
            category_stats[cat]["completed"] += 1

        # Analyze by due date day/hour
        due = task.get("due_date")
        if due:
            try:
                dt = datetime.fromisoformat(due.replace("Z", "+00:00"))
                day_name = dt.strftime("%A")  # Monday, Tuesday, etc.
                hour = dt.hour

                day_stats[day_name]["total"] += 1
                if task.get("completed"):
                    day_stats[day_name]["completed"] += 1

                hour_stats[hour]["total"] += 1
                if task.get("completed"):
                    hour_stats[hour]["completed"] += 1
            except Exception:
                pass

    # Find problematic patterns
    patterns = []

    # Categories with low completion
    for cat, stats in category_stats.items():
        if stats["total"] >= 3:
            rate = stats["completed"] / stats["total"]
            if rate < 0.4:
                patterns.append({
                    "type": "low_completion_category",
                    "category": cat,
                    "completion_rate": round(rate * 100, 1),
                    "total": stats["total"],
                })

    # Days with low completion
    for day, stats in day_stats.items():
        if stats["total"] >= 2:
            rate = stats["completed"] / stats["total"]
            if rate < 0.3:
                patterns.append({
                    "type": "low_completion_day",
                    "day": day,
                    "completion_rate": round(rate * 100, 1),
                    "total": stats["total"],
                })

    # Peak productive hours
    productive_hours = [
        {"hour": h, "rate": round(s["completed"] / s["total"] * 100, 1)}
        for h, s in hour_stats.items()
        if s["total"] >= 2 and s["completed"] / s["total"] > 0.7
    ]
    if productive_hours:
        best = max(productive_hours, key=lambda x: x["rate"])
        patterns.append({
            "type": "peak_hour",
            "hour": best["hour"],
            "completion_rate": best["rate"],
        })

    return {
        "patterns": patterns,
        "category_stats": dict(category_stats),
        "day_stats": dict(day_stats),
        "total_analyzed": len(tasks),
    }


# ===== MEMORY INSIGHTS (RAG + Gemini) =====

async def generate_memory_insights(user_id: str) -> list:
    """
    Use habit analysis + Gemini to generate personalized, actionable insights.
    These are smarter than generic suggestions — they reference the user's actual data.
    """
    habits = await analyze_habits(user_id)

    if habits["total_analyzed"] == 0:
        return [
            {"icon": "🌱", "message": "Add some tasks to start getting personalized insights!", "type": "onboarding"},
        ]

    # Build a summary for Gemini
    patterns_summary = json.dumps(habits["patterns"], indent=2)

    prompt = f"""You are a productivity coach AI. Based on this user's task completion data, generate 3-5 specific, personalized insights.

User's patterns:
{patterns_summary}

Total tasks analyzed: {habits['total_analyzed']}

Generate insights that:
1. Reference specific patterns (e.g., "You skip Fitness tasks on Wednesdays")
2. Suggest concrete actions (e.g., "Move gym to evening", "Set a reminder at 8 AM")
3. Are encouraging, not judgmental
4. Mix Hindi and English naturally if patterns suggest a Hinglish user

Return ONLY a valid JSON array:
[
  {{
    "icon": "emoji",
    "type": "habit_pattern|peak_hour|skip_warning|streak|suggestion",
    "message": "specific insight message",
    "action": "optional button label like 'Reschedule' or null"
  }}
]

Return ONLY the JSON array."""

    try:
        model = genai.GenerativeModel("gemini-1.5-pro")
        response = model.generate_content(prompt)
        raw = response.text.strip()
        json_match = re.search(r'\[.*\]', raw, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        return json.loads(raw)
    except Exception:
        # Fallback: convert raw patterns to insights
        insights = []
        for p in habits["patterns"][:4]:
            if p["type"] == "low_completion_category":
                insights.append({
                    "icon": "⚠️",
                    "type": "skip_warning",
                    "message": f"You complete only {p['completion_rate']}% of {p['category']} tasks. Try scheduling them at your peak hours.",
                    "action": "Reschedule",
                })
            elif p["type"] == "low_completion_day":
                insights.append({
                    "icon": "📅",
                    "type": "habit_pattern",
                    "message": f"You tend to miss tasks on {p['day']}s ({p['completion_rate']}% completion). Consider lighter scheduling.",
                    "action": None,
                })
            elif p["type"] == "peak_hour":
                hour = p["hour"]
                time_str = f"{hour}:00 {'AM' if hour < 12 else 'PM'}"
                insights.append({
                    "icon": "⚡",
                    "type": "peak_hour",
                    "message": f"Your peak productivity is around {time_str}. Schedule important tasks then!",
                    "action": None,
                })
        return insights or [{"icon": "🎯", "type": "suggestion", "message": "Keep completing tasks to unlock personalized insights!", "action": None}]


# ===== WEEKLY PERFORMANCE REVIEW (Feature 4) =====

async def generate_weekly_review(user_id: str) -> dict:
    """
    Generate a personalized AI weekly performance review.

    Analyzes last 7 days of tasks + habit patterns and returns:
    {
      "score": 78,
      "grade": "B+",
      "summary": "Great week! 80% tasks done before 10 AM...",
      "strengths": ["Morning productivity", "Work category"],
      "improvements": ["Evening tasks often skipped"],
      "recommendation": "Schedule hard tasks before noon",
      "stats": { "total": 20, "completed": 16, "completion_rate": 80 }
    }
    """
    supabase = get_supabase()

    # Get tasks from last 7 days
    week_ago = (datetime.now() - timedelta(days=7)).isoformat()
    result = (
        supabase.table("tasks")
        .select("*")
        .eq("user_id", user_id)
        .gte("created_at", week_ago)
        .execute()
    )
    tasks = result.data or []

    # Get habit data
    habits_data = await analyze_habits(user_id)

    # Compute basic stats
    total = len(tasks)
    completed = sum(1 for t in tasks if t.get("completed"))
    completion_rate = round((completed / total * 100) if total > 0 else 0, 1)

    # Score: weighted by completion rate + consistency
    score = min(100, int(completion_rate * 0.8 + min(total * 2, 20)))
    grade = (
        "A+" if score >= 95 else "A" if score >= 90 else "B+" if score >= 85
        else "B" if score >= 80 else "C+" if score >= 70 else "C" if score >= 60
        else "D" if score >= 50 else "F"
    )

    # Build context for Gemini
    category_breakdown = {}
    for task in tasks:
        cat = task.get("category", "General")
        if cat not in category_breakdown:
            category_breakdown[cat] = {"total": 0, "completed": 0}
        category_breakdown[cat]["total"] += 1
        if task.get("completed"):
            category_breakdown[cat]["completed"] += 1

    prompt = f"""You are a productivity coach AI. Generate a personalized weekly performance review.

User's last 7 days:
- Total tasks: {total}
- Completed: {completed}
- Completion rate: {completion_rate}%
- Score: {score}/100 ({grade})
- Category breakdown: {json.dumps(category_breakdown)}
- Habit patterns: {json.dumps(habits_data.get('patterns', []))}

Generate a review in the following JSON format:
{{
  "summary": "2-3 sentence narrative about the week (mix Hindi/English naturally)",
  "strengths": ["specific strength 1", "specific strength 2"],
  "improvements": ["specific area 1", "specific area 2"],
  "recommendation": "One concrete action for next week"
}}

Rules:
- Be specific, reference actual data (categories, times, rates)
- Be encouraging and motivating
- Use Hinglish naturally (mix Hindi words like "aapne", "bahut", "lekin")
- Keep each item concise (max 10 words)
Return ONLY valid JSON."""

    try:
        model = genai.GenerativeModel("gemini-1.5-pro")
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(
                temperature=0.7,
                response_mime_type="application/json",
            ),
        )
        ai_review = json.loads(response.text)
    except Exception:
        # Fallback review
        ai_review = {
            "summary": f"Aapne is hafte {completed}/{total} tasks complete kiye ({completion_rate}%). {'Bahut achha!' if completion_rate >= 70 else 'Thoda aur mehnat karo!'}",
            "strengths": [f"{completion_rate}% completion rate"] + (
                [f"Strong in {max(category_breakdown, key=lambda c: category_breakdown[c]['completed'] / max(category_breakdown[c]['total'], 1))} tasks"]
                if category_breakdown else []
            ),
            "improvements": ["Evening task completion"] if completion_rate < 80 else ["Maintain consistency"],
            "recommendation": "Schedule your 3 most important tasks the night before",
        }

    return {
        "score": score,
        "grade": grade,
        "summary": ai_review.get("summary", ""),
        "strengths": ai_review.get("strengths", []),
        "improvements": ai_review.get("improvements", []),
        "recommendation": ai_review.get("recommendation", ""),
        "stats": {
            "total": total,
            "completed": completed,
            "completion_rate": completion_rate,
            "week_start": week_ago[:10],
        },
    }

