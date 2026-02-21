"""
Vision Service — Multimodal image-to-tasks extraction using Gemini 1.5 Flash
Supports: handwritten notes, whiteboards, shopping bills, screenshots
"""

import base64
from typing import List
import google.generativeai as genai
from config import settings

genai.configure(api_key=settings.GEMINI_API_KEY)

# Use Flash for vision — faster and cheaper than Pro for image tasks
vision_model = genai.GenerativeModel("gemini-1.5-flash")


async def extract_tasks_from_image(image_bytes: bytes, mime_type: str = "image/jpeg") -> dict:
    """
    Send an image to Gemini 1.5 Flash and extract all tasks/todos from it.

    Handles:
    - Handwritten to-do lists
    - Whiteboard notes
    - Shopping bills / receipts
    - Meeting notes screenshots
    - Sticky notes

    Returns:
        {
          "tasks": [{"title": str, "category": str, "priority": str}],
          "raw_text": str,
          "count": int
        }
    """
    prompt = """You are an AI that extracts tasks and to-do items from images.

Look at this image carefully. It may contain:
- Handwritten notes or to-do lists
- Whiteboard content
- Shopping lists or bills
- Meeting notes
- Sticky notes or reminders

Extract ALL actionable tasks, items, or todos you can see.

Return ONLY valid JSON in this exact format:
{
  "raw_text": "All text you can read from the image",
  "tasks": [
    {
      "title": "Task title (clear and actionable)",
      "category": "Work|Shopping|Fitness|Health|Learning|Travel|Personal|General",
      "priority": "high|medium|low"
    }
  ]
}

Rules:
- Each distinct item = one task
- Infer category from context (grocery items → Shopping, meeting notes → Work)
- Infer priority: urgent/important words → high, normal → medium, someday → low
- If the image has no tasks, return {"raw_text": "", "tasks": []}
- Do NOT add tasks that aren't in the image
- Return ONLY the JSON, no other text"""

    try:
        # Build the image part for Gemini
        image_part = {
            "mime_type": mime_type,
            "data": base64.b64encode(image_bytes).decode("utf-8"),
        }

        response = vision_model.generate_content(
            [prompt, image_part],
            generation_config=genai.types.GenerationConfig(
                temperature=0.1,
                response_mime_type="application/json",
            ),
        )

        import json
        result = json.loads(response.text)

        return {
            "tasks": result.get("tasks", []),
            "raw_text": result.get("raw_text", ""),
            "count": len(result.get("tasks", [])),
            "success": True,
        }

    except Exception as e:
        return {
            "tasks": [],
            "raw_text": "",
            "count": 0,
            "success": False,
            "error": str(e),
        }
