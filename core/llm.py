"""
LLM Summarization via Google Gemini (google-genai SDK).
Prompts imported from prompts.py. Config imported from config.py.
"""
import os
import json
import time
import functools
import jsonschema
from config import GEMINI_MODEL, GEMINI_TEMPERATURE, GEMINI_MAX_RETRIES, GEMINI_INITIAL_BACKOFF, SCHEMA_PATH
from prompts import SYSTEM_INSTRUCTION, MINUTES_PROMPT
from utils.logger import get_logger

logger = get_logger("core.llm")


def quota_guard(max_retries: int = None, initial_backoff: int = None):
    """
    Decorator factory for exponential backoff on quota/rate-limit errors.
    """
    _max_retries = max_retries if max_retries is not None else GEMINI_MAX_RETRIES
    _initial_backoff = initial_backoff if initial_backoff is not None else GEMINI_INITIAL_BACKOFF

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            retries = 0
            backoff = _initial_backoff
            while retries < _max_retries:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    err_str = str(e).lower()
                    if "429" in err_str or "quota" in err_str or "exhausted" in err_str or "resource" in err_str:
                        logger.warning(
                            f"Quota/Rate limit hit. Retrying in {backoff}s... "
                            f"(Attempt {retries + 1}/{_max_retries})"
                        )
                        time.sleep(backoff)
                        retries += 1
                        backoff *= 2
                    else:
                        raise
            raise RuntimeError(
                f"LLM request failed after {_max_retries} retries due to rate limiting. "
                f"Consider waiting or upgrading your Gemini plan."
            )
        return wrapper
    return decorator


class Summarizer:
    def __init__(self, schema_path: str = None, model_name: str = None):
        from dotenv import load_dotenv
        load_dotenv()

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY environment variable is not set. "
                "Set it in your .env file or OS environment."
            )

        from google import genai
        self._client = genai.Client(api_key=api_key)
        self._model_name = model_name or GEMINI_MODEL

        resolved_schema_path = schema_path or SCHEMA_PATH
        if not os.path.exists(resolved_schema_path):
            raise FileNotFoundError(f"Schema file not found: {resolved_schema_path}")

        with open(resolved_schema_path, "r", encoding="utf-8") as f:
            self.response_schema = json.load(f)

        logger.info(f"Summarizer initialized with model '{self._model_name}', schema: {resolved_schema_path}")

    @quota_guard()
    def generate_minutes(self, transcript_text: str, metadata: dict) -> dict:
        """
        Sends the REDACTED transcript + metadata to Gemini.
        Returns the parsed and validated JSON dictionary.
        """
        if not transcript_text or not transcript_text.strip():
            raise ValueError("Cannot generate minutes from empty transcript.")

        logger.info(f"Sending prompt to LLM (transcript len: {len(transcript_text)} chars)...")

        # Build prompt from centralized template
        prompt = MINUTES_PROMPT.format(
            date=metadata.get("date", "Unknown"),
            start_time=metadata.get("start", "Unknown"),
            attendees=metadata.get("attendees", "Unknown"),
            transcript=transcript_text,
        )

        response = self._client.models.generate_content(
            model=self._model_name,
            contents=prompt,
            config={
                "system_instruction": SYSTEM_INSTRUCTION,
                "response_mime_type": "application/json",
                "response_schema": self.response_schema,
                "temperature": GEMINI_TEMPERATURE,
            }
        )

        if not response.text:
            raise ValueError("Empty response from LLM.")

        try:
            minutes = json.loads(response.text)
        except json.JSONDecodeError as e:
            logger.error(f"LLM returned invalid JSON: {e}")
            logger.error(f"Raw response: {response.text[:500]}")
            raise ValueError(f"Failed to parse LLM response as JSON: {e}")

        # Validate against schema
        try:
            jsonschema.validate(instance=minutes, schema=self.response_schema)
            logger.info("LLM response validated against JSON schema.")
        except jsonschema.ValidationError as e:
            logger.warning(f"LLM response failed schema validation: {e.message}")
            logger.warning("Proceeding with partial data — some fields may be missing.")

        logger.info("Successfully received generated JSON minutes from LLM.")
        return minutes
