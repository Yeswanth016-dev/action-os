from types import SimpleNamespace
from pathlib import Path
from unittest.mock import Mock

import io
import logging
import wave

import pytest
from fastapi.testclient import TestClient

from app import main, voice

FIXTURES = Path(__file__).parent / "fixtures"


def test_transcribe_uses_saaras_and_returns_editable_text(monkeypatch):
    sdk = Mock()
    sdk.speech_to_text.transcribe.return_value = SimpleNamespace(
        transcript="నాకు ఒక ప్రణాళిక కావాలి", language_code="te-IN"
    )
    monkeypatch.setattr(voice, "sarvam_client", lambda: sdk)
    response = TestClient(main.app).post(
        "/api/voice/transcribe",
        data={"user_id": "student", "language_code": "te-IN"},
        files={"file": ("recording.webm", (FIXTURES / "browser-speech.webm").read_bytes(),
                        "audio/webm;codecs=opus")},
    )
    assert response.status_code == 200
    assert response.json()["transcript"] == "నాకు ఒక ప్రణాళిక కావాలి"
    args = sdk.speech_to_text.transcribe.call_args.kwargs
    assert args["model"] == "saaras:v4"
    assert args["mode"] == "codemix"
    assert args["language_code"] == "te-IN"
    assert args["file"][1] == (FIXTURES / "browser-speech.webm").read_bytes()
    assert args["file"][2] == "audio/webm"


def test_transcribe_rejects_unsupported_or_empty_audio(monkeypatch):
    sdk = Mock()
    monkeypatch.setattr(voice, "sarvam_client", lambda: sdk)
    client = TestClient(main.app)
    for filename, content in [("notes.txt", b"abc"), ("audio.wav", b"")]:
        response = client.post("/api/voice/transcribe", data={"user_id": "student"},
                               files={"file": (filename, content, "application/octet-stream")})
        assert response.status_code == 422
    sdk.speech_to_text.transcribe.assert_not_called()


def test_speech_uses_v4_personas_and_chunks(monkeypatch):
    sdk = Mock()
    sdk.text_to_speech.convert.return_value = SimpleNamespace(audios=["YXVkaW8="])
    monkeypatch.setattr(voice, "sarvam_client", lambda: sdk)
    client = TestClient(main.app)
    for language, persona, text in [
        ("en-IN", "simran_en_customer", "Hello"),
        ("te-IN", "kavitha_te_conversation", "నమస్కారం"),
    ]:
        response = client.post("/api/voice/synthesize", json={
            "user_id": "student", "language_code": language, "text": text,
        })
        assert response.json() == {"audios": ["YXVkaW8="], "format": "mp3"}
        args = sdk.text_to_speech.convert.call_args.kwargs
        assert args["output_audio_codec"] == "mp3"
        assert args["model"] == "bulbul:v4-flash"
        assert args["speaker"] == persona
        assert args["language_code"] == language
    sdk.text_to_speech.convert.reset_mock()
    response = client.post("/api/voice/synthesize", json={
        "user_id": "student", "language_code": "en-IN", "text": "word " * 700,
    })
    assert response.status_code == 200
    assert sdk.text_to_speech.convert.call_count == 2
    assert all(len(call.kwargs["text"]) <= 2500 for call in sdk.text_to_speech.convert.call_args_list)


def test_speech_failure_keeps_text_available(monkeypatch):
    sdk = Mock()
    sdk.text_to_speech.convert.side_effect = RuntimeError("provider unavailable")
    monkeypatch.setattr(voice, "sarvam_client", lambda: sdk)
    response = TestClient(main.app).post("/api/voice/synthesize", json={
        "user_id": "student", "language_code": "en-IN", "text": "Hello",
    })
    assert response.status_code == 503
    assert "read the reply" in response.json()["detail"]


def test_chat_retries_wrong_reply_language(monkeypatch, tmp_path):
    import json
    import sarvamai

    sdk = Mock()
    sdk.chat.completions_v2.side_effect = [
        SimpleNamespace(choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(
            content=json.dumps({"reply": reply, "available_minutes": None, "tasks": []})
        ))])
        for reply in ["నమస్కారం", "Hello, what would you like to plan?"]
    ]
    monkeypatch.setenv("SARVAM_API_KEY", "test-placeholder")
    monkeypatch.setattr(sarvamai, "SarvamAI", lambda **kwargs: sdk)
    response = TestClient(main.app).post("/api/chat", json={
        "user_id": "student", "message": "Hello", "response_language": "en-IN",
    })
    assert response.status_code == 200
    assert response.json()["reply"].startswith("Hello")
    assert sdk.chat.completions_v2.call_count == 2


@pytest.mark.parametrize(("filename", "browser_mime", "provider_mime"), [
    ("browser-speech.webm", "audio/webm;codecs=opus", "audio/webm"),
    ("browser-speech.m4a", "audio/mp4;codecs=opus", "audio/mp4"),
])
def test_chrome_recordings_use_accepted_mime(monkeypatch, caplog, filename, browser_mime, provider_mime):
    sdk = Mock()
    sdk.speech_to_text.transcribe.return_value = SimpleNamespace(
        transcript="Please plan a short study session for tomorrow.", language_code="en-IN"
    )
    monkeypatch.setattr(voice, "sarvam_client", lambda: sdk)
    audio = (FIXTURES / filename).read_bytes()
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        response = TestClient(main.app).post("/api/voice/transcribe",
            data={"user_id": "student", "recorded_seconds": "2.8"},
            files={"file": (filename, audio, browser_mime)})
    assert response.status_code == 200
    assert sdk.speech_to_text.transcribe.call_args.kwargs["file"] == (filename, audio, provider_mime)
    assert browser_mime in caplog.text
    assert f"bytes={len(audio)}" in caplog.text
    assert "duration_seconds=" in caplog.text
    assert "status=200" in caplog.text


def test_provider_error_is_logged_and_explained(monkeypatch, caplog):
    class ProviderError(Exception):
        status_code = 400
        body = {"error": {"message": "Invalid file type; key=test-secret-value"}}

    sdk = Mock()
    sdk.speech_to_text.transcribe.side_effect = ProviderError()
    monkeypatch.setenv("SARVAM_API_KEY", "test-secret-value")
    monkeypatch.setattr(voice, "sarvam_client", lambda: sdk)
    response = TestClient(main.app).post("/api/voice/transcribe",
        data={"user_id": "student"},
        files={"file": ("recording.webm", (FIXTURES / "browser-speech.webm").read_bytes(),
                        "audio/webm;codecs=opus")})
    assert response.status_code == 422
    assert "HTTP 400" in response.json()["detail"]
    assert "status=400" in caplog.text
    assert "Invalid file type" in caplog.text
    assert "test-secret-value" not in caplog.text


@pytest.mark.parametrize(("seconds", "expected"), [(0.1, "too short"), (31, "exceeds 30")])
def test_rejects_invalid_duration_before_provider(monkeypatch, seconds, expected):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\x00\x00" * int(16000 * seconds))
    sdk = Mock()
    monkeypatch.setattr(voice, "sarvam_client", lambda: sdk)
    response = TestClient(main.app).post("/api/voice/transcribe",
        data={"user_id": "student"}, files={"file": ("recording.wav", buffer.getvalue(), "audio/wav")})
    assert response.status_code == 422
    assert expected in response.json()["detail"]
    sdk.speech_to_text.transcribe.assert_not_called()


def test_speech_response_stays_below_function_limit(monkeypatch):
    sdk = Mock()
    sdk.text_to_speech.convert.return_value = SimpleNamespace(audios=["A" * 3_800_000])
    monkeypatch.setattr(voice, "sarvam_client", lambda: sdk)
    response = TestClient(main.app).post("/api/voice/synthesize", json={
        "user_id": "student", "language_code": "en-IN", "text": "Hello",
    })
    assert response.status_code == 413
