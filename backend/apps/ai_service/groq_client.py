"""
Groq API client wrapper.

All Groq calls go through this module. The API key is read from Django
settings (loaded from .env). Never exposed to the React frontend.

Usage:
    from apps.ai_service.groq_client import call_groq
    result = call_groq(messages=[...], response_format={"type": "json_object"})
"""
import json
import logging
from typing import List, Dict, Any, Optional

import groq
from django.conf import settings

logger = logging.getLogger(__name__)

_client = None


def _get_client():
    global _client
    if _client is None:
        api_key = getattr(settings, "GROQ_API_KEY", "")
        if not api_key:
            raise RuntimeError(
                "GROQ_API_KEY is not configured. Add it to your .env file."
            )
        from groq import Groq
        _client = Groq(api_key=api_key)
    return _client


def call_groq(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    response_format: Optional[Dict] = None,
    temperature: float = 0.4,
    max_tokens: int = 4096,
) -> str:
    """
    Make a chat completion request to Groq and return the response text.
    
    Args:
        messages: List of {role, content} dicts.
        model: Override the default model from settings.
        response_format: e.g. {"type": "json_object"} for structured output.
        temperature: Sampling temperature.
        max_tokens: Maximum response tokens.
    
    Returns:
        The model's response text.
    
    Raises:
        RuntimeError if GROQ_API_KEY is not configured.
        Exception if the Groq API call fails.
    """
    client = _get_client()
    model_name = model or getattr(settings, "GROQ_MODEL", "llama-3.3-70b-versatile")

    kwargs: Dict[str, Any] = {
        "model": model_name,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if response_format:
        kwargs["response_format"] = response_format

    logger.info("Groq call: model=%s, messages=%d", model_name, len(messages))
    try:
        completion = client.chat.completions.create(**kwargs)
    except groq.RateLimitError as e:
        logger.exception("Groq rate limit hit (model=%s)", model_name)
        raise RuntimeError(
            "The AI provider is temporarily rate-limited. Please try again in a minute."
        ) from e
    except groq.APIStatusError as e:
        # Any other Groq HTTP-status error (auth, bad request, provider outage, etc).
        # The SDK's own exception text can include internal details (org id,
        # model name, vendor billing links) that must never reach the client.
        logger.exception(
            "Groq API error (model=%s, status=%s)", model_name, getattr(e, "status_code", "?")
        )
        raise RuntimeError(
            "The AI provider returned an error. Please try again in a moment."
        ) from e
    text = completion.choices[0].message.content or ""
    logger.info("Groq response: %d chars", len(text))
    return text


def call_groq_json(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    temperature: float = 0.3,
    max_tokens: int = 4096,
) -> Dict[str, Any]:
    """
    Call Groq requesting JSON output. Parses and returns the JSON dict.
    Retries once if the initial response is not valid JSON.
    """
    for attempt in range(2):
        try:
            text = call_groq(
                messages=messages,
                model=model,
                response_format={"type": "json_object"},
                temperature=temperature,
                max_tokens=max_tokens,
            )
            # Strip markdown code fences if present
            text = text.strip()
            if text.startswith("```json"):
                text = text[7:]
            if text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            return json.loads(text.strip())
        except json.JSONDecodeError as e:
            logger.warning("Groq JSON parse failed (attempt %d): %s", attempt + 1, e)
            if attempt == 1:
                raise
    return {}
