"""Speech endpoints for the same chat workspace."""
import os
import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from imageio_ffmpeg import get_ffmpeg_exe
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/voice", tags=["voice"])
Language = Literal["en-IN", "te-IN"]
MAX_AUDIO_BYTES = 4_000_000
MAX_SPEECH_RESPONSE_BYTES = 3_800_000
MIME_BY_EXTENSION = {
    ".wav": "audio/wav", ".mp3": "audio/mpeg", ".aac": "audio/aac",
    ".m4a": "audio/mp4", ".mp4": "audio/mp4", ".aiff": "audio/aiff",
    ".ogg": "audio/ogg", ".opus": "audio/opus", ".flac": "audio/flac",
    ".amr": "audio/amr", ".wma": "audio/x-ms-wma", ".webm": "audio/webm",
}
PERSONAS = {"en-IN": "simran_en_customer", "te-IN": "kavitha_te_conversation"}
logger = logging.getLogger("uvicorn.error")


def safe_log(value) -> str:
    text = str(value)
    key = os.getenv("SARVAM_API_KEY")
    if key:
        text = text.replace(key, "[redacted]")
    return text.replace("\n", " ").replace("\r", " ")[:2000]


def audio_duration(audio: bytes, extension: str) -> float:
    """Decode actual frames, including WebM files without a duration header."""
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / ("upload" + extension)
        path.write_bytes(audio)
        try:
            result = subprocess.run(
                [get_ffmpeg_exe(), "-nostdin", "-v", "error", "-i", str(path),
                 "-map", "0:a:0", "-t", "31", "-ac", "1", "-ar", "16000",
                 "-f", "s16le", "pipe:1"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20, check=False,
            )
        except (OSError, RuntimeError, subprocess.TimeoutExpired):
            raise HTTPException(422, "Audio could not be decoded. Please record again or type your goal.") from None
    if result.returncode != 0 or not result.stdout:
        raise HTTPException(422, "Recording contains no readable audio. Please record again or type your goal.")
    return len(result.stdout) / 32000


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
    recorded_seconds: float | None = Form(None, ge=0, le=3600),
):
    filename = Path(file.filename or "").name
    extension = Path(filename).suffix.lower()
    if extension not in MIME_BY_EXTENSION:
        raise HTTPException(422, "Unsupported audio format")
    audio = file.file.read(MAX_AUDIO_BYTES + 1)
    logger.info("Voice upload mime=%s bytes=%d recorded_seconds=%s",
                safe_log(file.content_type), file.size if file.size is not None else len(audio),
                safe_log(recorded_seconds))
    if not audio or len(audio) > MAX_AUDIO_BYTES:
        raise HTTPException(422, "Audio must be nonempty and at most 4 MB")
    duration = audio_duration(audio, extension)
    logger.info("Voice decoded duration_seconds=%.3f", duration)
    if duration < 0.2:
        raise HTTPException(422, "Recording is too short. Please record again or type your goal.")
    if duration > 30:
        raise HTTPException(422, "Recording exceeds 30 seconds. Please make a shorter recording.")
    # Sarvam checks the complete part Content-Type against an allowlist.
    # MediaRecorder adds parameters such as ;codecs=opus, which it rejects.
    provider_mime = MIME_BY_EXTENSION[extension]
    logger.info("Sarvam transcription upload mime=%s", provider_mime)
    client = sarvam_client()
    try:
        result = client.speech_to_text.transcribe(
            file=(filename, audio, provider_mime),
            model="saaras:v4",
            mode="codemix",
            language_code=language_code,
        )
    except Exception as exc:
        status = getattr(exc, "status_code", None)
        body = getattr(exc, "body", type(exc).__name__)
        logger.warning("Sarvam transcription status=%s body=%s", safe_log(status), safe_log(body))
        if status == 400:
            raise HTTPException(422, "Speech service rejected the recording (HTTP 400). Please record again or type your goal.") from None
        if status == 429:
            raise HTTPException(503, "Speech service is busy. Please try again or type your goal.") from None
        raise HTTPException(503, "Speech service is unavailable. Please try again or type your goal.") from None
    logger.info("Sarvam transcription status=200 body=none")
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
                output_audio_codec="mp3",
            )
            if not result.audios:
                raise ValueError("No audio returned")
            audios.extend(result.audios)
            if sum(len(audio) for audio in audios) + 1024 > MAX_SPEECH_RESPONSE_BYTES:
                raise HTTPException(413, "Speech reply is too long. Please play a shorter reply.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "Speech playback unavailable. You can still read the reply.") from None
    return {"audios": audios, "format": "mp3"}
