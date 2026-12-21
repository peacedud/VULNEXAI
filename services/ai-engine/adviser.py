"""The model can select a review checklist. It cannot invent or verify findings."""

import json
from typing import Literal
import httpx
from pydantic import BaseModel, ConfigDict, Field
from config import settings as cfg

ADVICE = {
    "context": "Check whether the cited revision is deployed. Record differences between the reported and current configurations.",
    "location": "Match the original report to the exact file revision. Request the missing component or location from the report author.",
    "build": "Compare the declaration with the version in the reviewed build and record how dependency resolution is controlled.",
    "review": "Ask a second reviewer to check the evidence and record any conflicting observations.",
}


class Advice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    choices: list[Literal["context", "location", "build", "review"]] = Field(
        max_length=50
    )


def available():
    p = cfg.ai_provider
    return bool(
        p != "off"
        and cfg.ai_model
        and (p == "ollama" or getattr(cfg, p + "_api_key").get_secret_value())
    )


def consult(items):
    if not available():
        raise RuntimeError("Provider unavailable")
    records = [
        {
            "level": x["severity"],
            "confidence": x["confidence"],
            "location": x["evidence"].get("location_in_upload", False),
            "manifest": "declared" in x["evidence"],
        }
        for x in items
    ]
    prompt = (
        'Select one defensive review step per item in order. Return only JSON {"choices":[...]}. Values: context for deployment relevance, location for missing evidence, build for manifest declarations, review for a second opinion. Input: '
        + json.dumps(records)
    )
    p = cfg.ai_provider
    payload = {"model": cfg.ai_model, "messages": [{"role": "user", "content": prompt}]}
    headers = {}
    if p != "ollama":
        key = getattr(cfg, p + "_api_key").get_secret_value()
    if p == "openai":
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": "Bearer " + key}
        payload["response_format"] = {"type": "json_object"}
    elif p == "anthropic":
        url = "https://api.anthropic.com/v1/messages"
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        payload["max_tokens"] = 1024
    elif p == "gemini":
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            + cfg.ai_model
            + ":generateContent"
        )
        headers = {"x-goog-api-key": key}
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }
    else:
        url = cfg.ollama_url.rstrip("/") + "/api/chat"
        payload.update(stream=False, format="json")
    with httpx.stream(
        "POST",
        url,
        headers=headers,
        json=payload,
        timeout=14,
        follow_redirects=False,
        trust_env=False,
    ) as r:
        r.raise_for_status()
        raw = bytearray()
        for part in r.iter_bytes():
            raw.extend(part)
            if len(raw) > 65536:
                raise ValueError()
    result = json.loads(raw)
    if p == "openai":
        text = result["choices"][0]["message"]["content"]
        tokens = result.get("usage", {}).get("total_tokens")
    elif p == "anthropic":
        text = result["content"][0]["text"]
        tokens = sum(result["usage"][k] for k in ["input_tokens", "output_tokens"])
    elif p == "gemini":
        text = result["candidates"][0]["content"]["parts"][0]["text"]
        tokens = result.get("usageMetadata", {}).get("totalTokenCount")
    else:
        text = result["message"]["content"]
        tokens = result["prompt_eval_count"] + result["eval_count"]
    choices = Advice.model_validate_json(text).choices
    if len(items) != len(choices):
        raise ValueError()
    return [ADVICE[k] for k in choices], tokens
