"""
Voice Router — Speech-to-Text (Whisper) and Text-to-Speech (ElevenLabs)
"""

from fastapi import APIRouter, UploadFile, File, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional
import io

from services import voice_service

router = APIRouter()


class TTSRequest(BaseModel):
    text: str
    voice_id: Optional[str] = None


@router.post("/stt")
async def speech_to_text(
    audio: UploadFile = File(..., description="Audio file (webm, mp3, wav, m4a)"),
):
    """
    Transcribe audio to text using OpenAI Whisper.
    Supports Hindi, English, and Hinglish automatically.

    - Upload audio as multipart/form-data
    - Returns transcribed text + detected language
    """
    allowed_types = ["audio/webm", "audio/mpeg", "audio/wav", "audio/mp4", "audio/ogg", "audio/x-m4a"]

    if audio.content_type and audio.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported audio format: {audio.content_type}. Use webm, mp3, wav, or m4a."
        )

    audio_bytes = await audio.read()
    if len(audio_bytes) == 0:
        raise HTTPException(status_code=400, detail="Audio file is empty")

    result = await voice_service.speech_to_text(audio_bytes, audio.filename or "audio.webm")

    if not result["success"]:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {result.get('error')}")

    return {
        "text": result["text"],
        "language": result["language"],
        "duration_seconds": result["duration"],
        "success": True,
    }


@router.post("/tts")
async def text_to_speech(request: TTSRequest):
    """
    Convert text to speech using ElevenLabs.
    Returns audio/mpeg stream.

    - Supports multilingual (Hindi + English)
    - Use voice_id to select a specific ElevenLabs voice
    """
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    if len(request.text) > 5000:
        raise HTTPException(status_code=400, detail="Text too long (max 5000 chars)")

    audio_bytes = await voice_service.text_to_speech(request.text, request.voice_id)

    return StreamingResponse(
        io.BytesIO(audio_bytes),
        media_type="audio/mpeg",
        headers={"Content-Disposition": "inline; filename=speech.mp3"},
    )


@router.get("/voices")
async def get_voices():
    """List all available ElevenLabs voices."""
    voices = await voice_service.get_available_voices()
    return {"voices": voices}
