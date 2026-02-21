# AI-Task Pro — System Architecture

## Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Browser)                        │
│  index.html + style.css + app.js                                 │
│                                                                  │
│  ┌──────────────┐   ┌──────────────┐   ┌──────────────────────┐ │
│  │  NLP Input   │   │  Mic Button  │   │   AI Suggestions     │ │
│  │  (text/voice)│   │  MediaRecorder│  │   Panel (RAG)        │ │
│  └──────┬───────┘   └──────┬───────┘   └──────────────────────┘ │
│         │                  │                                      │
└─────────┼──────────────────┼──────────────────────────────────────┘
          │                  │
          ▼                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                    FastAPI Backend (Port 8000)                    │
│                                                                  │
│  POST /api/nlp/contextual   POST /api/voice/stt                  │
│         │                          │                             │
│         ▼                          ▼                             │
│  ┌─────────────┐          ┌──────────────┐                       │
│  │   Gemini    │          │   Whisper    │                       │
│  │  1.5 Pro    │          │   (OpenAI)   │                       │
│  │  Intent     │          │   STT        │                       │
│  │  Classifier │          └──────┬───────┘                       │
│  └──────┬──────┘                 │ transcript                    │
│         │                        ▼                               │
│         │               POST /api/agent/run                      │
│         │                        │                               │
│         ▼                        ▼                               │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │              Agent Service (Gemini Function Calling)      │   │
│  │                                                           │   │
│  │  Tool Registry:                                           │   │
│  │  ┌──────────────┐ ┌────────────────┐ ┌───────────────┐  │   │
│  │  │  add_task    │ │create_calendar │ │  get_tasks    │  │   │
│  │  │  complete_   │ │_event          │ │  (filter/sort)│  │   │
│  │  │  task        │ │(Google Cal API)│ │               │  │   │
│  │  └──────────────┘ └────────────────┘ └───────────────┘  │   │
│  └──────────────────────────────────────────────────────────┘   │
│         │ reply text                                             │
│         ▼                                                        │
│  POST /api/voice/tts → ElevenLabs → MP3 stream → auto-play      │
│                                                                  │
│  GET /api/memory/insights → RAG habit analysis → AI suggestions  │
└─────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│              Supabase (PostgreSQL + pgvector)                     │
│                                                                  │
│  tasks table (+ 768-dim embedding column)                        │
│  subtasks table                                                  │
│  user_habits table (hour → completion_rate)                      │
│  focus_sessions table                                            │
│                                                                  │
│  match_tasks() RPC → cosine similarity search                    │
└─────────────────────────────────────────────────────────────────┘
```

---

## Phase 1: Contextual NLP Intent Routing

**Input:** `"Jaldi mein hu, grocery list dikhao"`

**Gemini Prompt Output:**

```json
{
  "intent": "filter",
  "confidence": 0.95,
  "data": { "category": "Shopping", "priority": "high" },
  "reply": "Theek hai! High priority Shopping tasks dikh rahe hain."
}
```

**Frontend Action:** `handleUIAction("filter", { category: "Shopping" })` → filters task list

---

## Phase 2: Agent System Instructions

```
You are an intelligent AI task management agent called "AI-Task Pro".

Your capabilities:
1. add_task — Add tasks to the user's task list
2. complete_task — Mark tasks as done
3. get_tasks — Retrieve and filter the task list
4. create_calendar_event — Book meetings and events on Google Calendar

Rules:
- Always use the appropriate tool. Never just describe what you would do.
- For time references: "kal" = tomorrow, "aaj" = today, "subah" = 9 AM
- After calling a tool, give a short, friendly confirmation
- If the user speaks Hindi/Hinglish, respond in Hindi/Hinglish
- Be concise. Max 2 sentences in your reply.
```

**Example Agent Flow:**

```
User: "Book a meeting with Rahul tomorrow at 3pm"
  → Gemini selects: create_calendar_event
  → Args: { title: "Meeting with Rahul", start_time: "2026-02-19T15:00:00" }
  → calendar_service.create_event() called
  → Reply: "Meeting with Rahul kal 3 PM ke liye book ho gaya! ✅"
```

---

## Phase 3: RAG Memory Pipeline

```
Task Created
    │
    ▼
embed_text(task.title)  ← Gemini text-embedding-004 (768-dim)
    │
    ▼
Store vector in tasks.embedding (pgvector)
    │
    ▼
On /api/memory/insights:
    │
    ├── analyze_habits() → detect skip patterns by category/day/hour
    │
    └── generate_memory_insights() → Gemini summarizes patterns
         Example: "You skip Fitness tasks on Wednesdays (20% completion).
                   Move gym to evening?"
```

**Semantic Search:**

```sql
SELECT title, 1 - (embedding <=> query_vector) AS similarity
FROM tasks
WHERE user_id = $1
ORDER BY embedding <=> query_vector
LIMIT 5;
```

---

## Phase 4: Voice Pipeline

```
User taps 🎤
    │
    ▼
MediaRecorder.start() → records audio/webm
    │
User taps 🎤 again → MediaRecorder.stop()
    │
    ▼
POST /api/voice/stt (multipart audio)
    │
    ▼
OpenAI Whisper → transcript: "Kal subah gym 9 baje"
    │
    ▼
POST /api/agent/run { text: transcript }
    │
    ▼
Agent selects add_task → creates task
Reply: "Gym kal subah 9 baje ke liye add ho gaya! 💪"
    │
    ▼
POST /api/voice/tts { text: reply }
    │
    ▼
ElevenLabs → MP3 audio stream
    │
    ▼
AudioContext.decodeAudioData() → auto-play
```

---

## Smart Rescheduling Algorithm (Future)

When a high-priority task deadline is missed:

```python
async def reschedule_day(user_id: str, missed_task_id: str):
    # 1. Get all pending tasks for today
    tasks = await get_tasks(user_id, completed=False)

    # 2. Get user's productive hours
    habits = await get_user_habits(user_id)
    peak_hours = sorted(habits, key=habits.get, reverse=True)[:3]

    # 3. Ask Gemini to re-prioritize
    prompt = f"""
    Missed task: {missed_task}
    Remaining tasks: {tasks}
    User's peak hours: {peak_hours}

    Re-order and reschedule these tasks optimally.
    Return updated schedule as JSON.
    """
    new_schedule = await gemini.generate(prompt)

    # 4. Update task due_dates in database
    for task in new_schedule:
        await update_task(task['id'], user_id, {'due_date': task['new_time']})
```

---

## Multi-Modal: Image → Tasks (Future)

```
User uploads photo of notice board
    │
    ▼
POST /api/vision/extract
    │
    ▼
Gemini Vision API → extract text from image
    │
    ▼
parse_task_nlp(extracted_text) → structured tasks
    │
    ▼
Bulk create tasks in database
```
