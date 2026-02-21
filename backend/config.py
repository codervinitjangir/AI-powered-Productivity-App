"""
Configuration — loads from .env file with startup validation.

CRITICAL keys: app won't start without them.
OPTIONAL keys: feature disabled with a warning log.
"""

import sys
import logging
from pydantic_settings import BaseSettings
from typing import List

logger = logging.getLogger("config")


class Settings(BaseSettings):
    # AI Keys (OPTIONAL — features disabled if missing)
    GEMINI_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    ELEVENLABS_API_KEY: str = ""
    ELEVENLABS_VOICE_ID: str = "21m00Tcm4TlvDq8ikWAM"

    # Supabase (CRITICAL — app won't start without these)
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_KEY: str = ""

    # Google Calendar (OPTIONAL)
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""

    # App
    APP_SECRET_KEY: str = "changeme"
    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000", "http://127.0.0.1:5500"]
    DEBUG: bool = True

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    def validate_and_log(self) -> None:
        """
        Called at startup. Validates keys and prints a feature status banner.
        Exits immediately if CRITICAL keys are missing.
        """
        errors = []
        warnings = []

        # ===== CRITICAL CHECKS =====
        if not self.SUPABASE_URL:
            errors.append("SUPABASE_URL is not set")
        if not self.SUPABASE_SERVICE_KEY:
            errors.append("SUPABASE_SERVICE_KEY is not set")

        # Security enforcement for Production
        if not self.DEBUG and self.APP_SECRET_KEY == "changeme":
            errors.append("APP_SECRET_KEY cannot be 'changeme' in production (DEBUG=False)")

        if errors:
            print("\n" + "=" * 60)
            print("❌  AI-TASK PRO — STARTUP FAILED")
            print("=" * 60)
            for e in errors:
                print(f"  CRITICAL: {e}")
            print("\nAdd these to your .env file (see .env.example)")
            print("=" * 60 + "\n")
            sys.exit(1)

        # ===== OPTIONAL CHECKS =====
        features = {}

        if self.GEMINI_API_KEY:
            features["🤖 Gemini AI (NLP + Agent)"] = "✅ Enabled"
        else:
            features["🤖 Gemini AI (NLP + Agent)"] = "⚠️  Disabled (set GEMINI_API_KEY)"
            warnings.append("GEMINI_API_KEY missing — AI features will use fallback")

        if self.OPENAI_API_KEY:
            features["🎤 Whisper STT"] = "✅ Enabled"
        else:
            features["🎤 Whisper STT"] = "⚠️  Disabled (set OPENAI_API_KEY)"

        if self.ELEVENLABS_API_KEY:
            features["🔊 ElevenLabs TTS"] = "✅ Enabled"
        else:
            features["🔊 ElevenLabs TTS"] = "⚠️  Disabled (set ELEVENLABS_API_KEY)"

        if self.GOOGLE_CLIENT_ID:
            features["📅 Google Calendar"] = "✅ Enabled"
        else:
            features["📅 Google Calendar"] = "⚠️  Disabled (set GOOGLE_CLIENT_ID)"

        if self.APP_SECRET_KEY == "changeme":
            features["🔐 Auth"] = "⚠️  Dev mode (set APP_SECRET_KEY for production)"
        else:
            features["🔐 Auth"] = "✅ JWT enabled"

        # ===== STARTUP BANNER =====
        print("\n" + "=" * 60)
        print("🚀  AI-TASK PRO — BACKEND STARTING")
        print("=" * 60)
        for name, status in features.items():
            print(f"  {name}: {status}")
        print("=" * 60 + "\n")

        for w in warnings:
            logger.warning(w)


settings = Settings()

