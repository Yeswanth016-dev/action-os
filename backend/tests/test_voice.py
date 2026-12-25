from types import SimpleNamespace
from unittest.mock import Mock

from fastapi.testclient import TestClient

from app import main, voice


def test_transcribe_uses_saaras_and_returns_editable_text(monkeypatch):
    sdk = Mock()
    sdk.speech_to_text.transcribe.return_value = SimpleNamespace(
        transcript="నాకు ఒక ప్రణాళిక కావాలి", language_code="te-IN"
    )
    monkeypatch.setattr(voice, "sarvam_client", lambda: sdk)
    response = TestClient(main.app).post(
        "/api/voice/transcribe",
        data={"user_id": "student", "language_code": "te-IN"},
        files={"file": ("recording.webm", b"audio bytes", "audio/webm")},
    )
    assert response.status_code == 200
    assert response.json()["transcript"] == "నాకు ఒక ప్రణాళిక కావాలి"
    args = sdk.speech_to_text.transcribe.call_args.kwargs
    assert args["model"] == "saaras:v4"
    assert args["mode"] == "codemix"
    assert args["language_code"] == "te-IN"
    assert args["file"][1] == b"audio bytes"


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
        assert response.json() == {"audios": ["YXVkaW8="], "format": "wav"}
        args = sdk.text_to_speech.convert.call_args.kwargs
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
