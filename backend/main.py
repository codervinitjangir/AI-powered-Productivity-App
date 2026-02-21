"""
AI-Task Pro — FastAPI Backend
Main application entry point
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager

from config import settings
from routers import tasks, nlp, voice, analytics, agent, memory, vision


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    settings.validate_and_log()  # Validates env vars, prints feature banner
    yield
    print("🛑 AI-Task Pro backend shutting down...")



app = FastAPI(
    title="AI-Task Pro API",
    description="AI-powered task manager backend with Gemini, Whisper & ElevenLabs",
    version="1.0.0",
    lifespan=lifespan,
)

# ===== CORS =====
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===== ROUTERS =====
app.include_router(tasks.router, prefix="/api/tasks", tags=["Tasks"])
app.include_router(nlp.router, prefix="/api/nlp", tags=["NLP"])
app.include_router(voice.router, prefix="/api/voice", tags=["Voice"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["Analytics"])
app.include_router(agent.router, prefix="/api/agent", tags=["Agent"])
app.include_router(memory.router, prefix="/api/memory", tags=["Memory"])
app.include_router(vision.router, prefix="/api/vision", tags=["Vision"])


@app.get("/")
async def root():
    return {"message": "AI-Task Pro API is running 🚀", "version": "1.0.0"}


@app.get("/health")
async def health():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
