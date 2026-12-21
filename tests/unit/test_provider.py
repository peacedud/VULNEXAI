import json
from contextlib import contextmanager
import adviser
from unittest.mock import patch
from types import SimpleNamespace
import pytest


@pytest.mark.parametrize(
    ("provider", "result"),
    [
        (
            "openai",
            {
                "choices": [{"message": {"content": '{"choices":["review"]}'}}],
                "usage": {"total_tokens": 12},
            },
        ),
        (
            "anthropic",
            {
                "content": [{"text": '{"choices":["review"]}'}],
                "usage": {"input_tokens": 8, "output_tokens": 4},
            },
        ),
        (
            "ollama",
            {
                "message": {"content": '{"choices":["review"]}'},
                "prompt_eval_count": 8,
                "eval_count": 4,
            },
        ),
        (
            "gemini",
            {
                "candidates": [
                    {"content": {"parts": [{"text": '{"choices":["review"]}'}]}}
                ],
                "usageMetadata": {"totalTokenCount": 12},
            },
        ),
    ],
)
def test_provider_contracts(provider, result):
    @contextmanager
    def stream(method, url, **kwargs):
        assert "never send this" not in str(kwargs["json"])
        yield SimpleNamespace(
            raise_for_status=lambda: None,
            iter_bytes=lambda: [json.dumps(result).encode()],
        )

    item = {
        "severity": "Low",
        "confidence": "Unknown",
        "component": "never send this",
        "evidence": {"file": "never send this", "location_in_upload": False},
    }
    with (
        patch.object(adviser.cfg, "ai_provider", provider),
        patch("adviser.available", return_value=True),
        patch("adviser.httpx.stream", stream),
    ):
        advice, tokens = adviser.consult([item])
    assert advice == [adviser.ADVICE["review"]]
    assert tokens == 12
