"""Speech endpoints for the same chat workspace."""
import os
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/voice", tags=["voice"])
Language = Literal["en-IN", "te-IN"]
MAX_AUDIO_BYTES = 8 * 1024 * 1024
AUDIO_EXTENSIONS = {
    ".wav", ".mp3", ".aac", ".m4a", ".aiff", ".ogg", ".opus", ".flac",
    ".mp4", ".amr", ".wma", ".webm",
}
PERSONAS = {"en-IN": "simran_en_customer", "te-IN": "kavitha_te_conversation"}


def sarvam_client():
    key = os.getenv("SARVAM_API_KEY")
    if not key:
        raise HTTPException(503, "Speech service unavailable")
    from sarvamai import SarvamAI
    return SarvamAI(api_subscription_key=key)


@router.post("/transcribe")
def transcribe(
    file: UploadFile = File(...),
    user_id: str = Form(..., min_length=1, max_length=128),
    language_code: Literal["unknown", "en-IN", "te-IN"] = Form("unknown"),
):
    filename = Path(file.filename or "").name
    if Path(filename).suffix.lower() not in AUDIO_EXTENSIONS:
        raise HTTPException(422, "Unsupported audio format")
    audio = file.file.read(MAX_AUDIO_BYTES + 1)
    if not audio or len(audio) > MAX_AUDIO_BYTES:
        raise HTTPException(422, "Audio must be nonempty and at most 8 MB")
    client = sarvam_client()
    try:
        result = client.speech_to_text.transcribe(
            file=(filename, audio, file.content_type or "application/octet-stream"),
            model="saaras:v4",
            mode="codemix",
            language_code=language_code,
        )
    except Exception:
        raise HTTPException(503, "Transcription failed. Please try a shorter recording or type your goal.") from None
    return {"transcript": result.transcript, "language_code": result.language_code}


class SpeechRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=4000)
    language_code: Language


def speech_chunks(text: str):
    """Keep each request below Bulbul's 2,500 character REST limit."""
    remaining = text.strip()
    while len(remaining) > 2400:
        cut = remaining.rfind(" ", 0, 2401)
        if cut < 1200:
            cut = 2400
        yield remaining[:cut]
        remaining = remaining[cut:].lstrip()
    if remaining:
        yield remaining


@router.post("/synthesize")
def synthesize(request: SpeechRequest):
    if not request.text.strip():
        raise HTTPException(422, "Text must not be blank")
    client = sarvam_client()
    audios = []
    try:
        for chunk in speech_chunks(request.text):
            result = client.text_to_speech.convert(
                text=chunk,
                language_code=request.language_code,
                model="bulbul:v4-flash",
                speaker=PERSONAS[request.language_code],
                output_audio_codec="wav",
            )
            if not result.audios:
                raise ValueError("No audio returned")
            audios.extend(result.audios)
    except Exception:
        raise HTTPException(503, "Speech playback unavailable. You can still read the reply.") from None
    return {"audios": audios, "format": "wav"}
