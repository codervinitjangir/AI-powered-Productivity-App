"""
Voice Service
Handles Speech-to-Text (OpenAI Whisper) and Text-to-Speech (ElevenLabs)
"""

import io
import httpx
from config import settings

# OpenAI client for Whisper (Optional)
try:
    from openai import AsyncOpenAI
    openai_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
except ImportError:
    openai_client = None


async def speech_to_text(audio_bytes: bytes, filename: str = "audio.webm") -> dict:
    """
    Transcribe audio using OpenAI Whisper API.
    Supports Hindi, English, and Hinglish.
    """
    if not openai_client:
        return {
            "text": "",
            "success": False,
            "error": "OpenAI library not installed. Voice features unavailable.",
        }

    try:
        audio_file = io.BytesIO(audio_bytes)
        audio_file.name = filename

        transcript = await openai_client.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file,
            language=None,  # Auto-detect language (supports Hindi)
            response_format="verbose_json",  # Get language detection info
        )

        return {
            "text": transcript.text,
            "language": getattr(transcript, "language", "unknown"),
            "duration": getattr(transcript, "duration", None),
            "success": True,
        }

    except Exception as e:
        return {
            "text": "",
            "language": "unknown",
            "duration": None,
            "success": False,
            "error": str(e),
        }


async def text_to_speech(text: str, voice_id: str = None) -> bytes:
    """
    Convert text to speech using ElevenLabs API.
    Returns audio bytes (mp3).
    """
    voice = voice_id or settings.ELEVENLABS_VOICE_ID

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice}"

    headers = {
        "xi-api-key": settings.ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }

    payload = {
        "text": text,
        "model_id": "eleven_multilingual_v2",  # Supports Hindi
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75,
            "style": 0.0,
            "use_speaker_boost": True,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            return response.content

    except Exception as e:
        raise RuntimeError(f"ElevenLabs TTS failed: {str(e)}")


async def get_available_voices() -> list:
    """
    Fetch available ElevenLabs voices.
    """
    url = "https://api.elevenlabs.io/v1/voices"
    headers = {"xi-api-key": settings.ELEVENLABS_API_KEY}

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()
            return [
                {
                    "voice_id": v["voice_id"],
                    "name": v["name"],
                    "category": v.get("category", ""),
                    "preview_url": v.get("preview_url", ""),
                }
                for v in data.get("voices", [])
            ]
    except Exception as e:
        return [{"error": str(e)}]
