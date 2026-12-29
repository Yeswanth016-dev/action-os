"""Structured generation adapter for optional workspace assistants."""
import json
import os
from typing import Protocol, TypeVar

from fastapi import HTTPException
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class StructuredProvider(Protocol):
    def generate(self, instruction: str, text: str, schema: type[T]) -> T: ...


class SarvamProvider:
    def generate(self, instruction: str, text: str, schema: type[T]) -> T:
        key = os.getenv("SARVAM_API_KEY")
        if not key:
            raise HTTPException(503, "Assistant unavailable")
        from sarvamai import SarvamAI
        definition = schema.model_json_schema()
        try:
            client = SarvamAI(api_subscription_key=key)
            result = client.chat.completions_v2(model="sarvam-105b", reasoning_effort="none", max_tokens=3072,
                messages=[{"role":"system", "content":instruction + " Return JSON matching: " + json.dumps(definition)},
                          {"role":"user", "content":text}],
                response_format={"type":"json_schema", "json_schema":{"name":"workspace_assistant", "strict":True, "schema":definition}})
            choice = result.choices[0]
            if choice.finish_reason != "stop":
                raise ValueError("Incomplete response")
            return schema.model_validate_json(choice.message.content)
        except Exception:
            raise HTTPException(503, "Assistant unavailable. Please try again.") from None
