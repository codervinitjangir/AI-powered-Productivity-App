# AI-Task Pro — Backend

A production-ready **FastAPI** backend for the AI-Task Pro task manager.

## 🏗️ Architecture

```
backend/
├── main.py                  # FastAPI app entry point
├── config.py                # Settings from .env
├── requirements.txt         # Python dependencies
├── schema.sql               # Supabase DB schema (run once)
├── .env.example             # Copy to .env and fill keys
├── services/
│   ├── gemini_service.py    # Gemini 1.5 Pro — NLP + AI planning
│   ├── voice_service.py     # Whisper STT + ElevenLabs TTS
│   └── database_service.py  # Supabase CRUD
└── routers/
    ├── tasks.py             # /api/tasks — Task CRUD
    ├── nlp.py               # /api/nlp  — NLP parse + AI plan
    ├── voice.py             # /api/voice — STT + TTS
    └── analytics.py         # /api/analytics — Stats + habits
```

## 🚀 Quick Start

### 1. Install dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Set up environment

```bash
cp .env.example .env
# Edit .env with your API keys
```

### 3. Set up Supabase database

- Create a project at [supabase.com](https://supabase.com)
- Go to **SQL Editor** and run `schema.sql`

### 4. Run the server

```bash
python main.py
# or
uvicorn main:app --reload --port 8000
```

### 5. View API docs

Open [http://localhost:8000/docs](http://localhost:8000/docs) for interactive Swagger UI.

---

## 📡 API Endpoints

| Method | Endpoint                     | Description                |
| ------ | ---------------------------- | -------------------------- |
| GET    | `/api/tasks/`                | List all tasks             |
| POST   | `/api/tasks/`                | Create task                |
| PUT    | `/api/tasks/{id}`            | Update task                |
| DELETE | `/api/tasks/{id}`            | Delete task                |
| PUT    | `/api/tasks/{id}/complete`   | Mark complete              |
| POST   | `/api/nlp/parse`             | Parse NLP input (Gemini)   |
| POST   | `/api/nlp/plan`              | Generate AI goal plan      |
| POST   | `/api/nlp/suggestions`       | Get AI suggestions         |
| POST   | `/api/voice/stt`             | Speech → Text (Whisper)    |
| POST   | `/api/voice/tts`             | Text → Speech (ElevenLabs) |
| GET    | `/api/voice/voices`          | List ElevenLabs voices     |
| GET    | `/api/analytics/summary`     | Task stats                 |
| GET    | `/api/analytics/habits`      | Productivity habits        |
| GET    | `/api/analytics/suggestions` | AI suggestions             |

---

## 🔑 Required API Keys

| Service           | Purpose                          | Get Key                                            |
| ----------------- | -------------------------------- | -------------------------------------------------- |
| **Google Gemini** | NLP parsing + AI planning        | [ai.google.dev](https://ai.google.dev)             |
| **OpenAI**        | Whisper speech-to-text           | [platform.openai.com](https://platform.openai.com) |
| **ElevenLabs**    | Text-to-speech                   | [elevenlabs.io](https://elevenlabs.io)             |
| **Supabase**      | Database (PostgreSQL + pgvector) | [supabase.com](https://supabase.com)               |
