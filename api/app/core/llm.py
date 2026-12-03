# api/app/core/llm.py

import asyncio
import os
import random

import instructor
from google.genai import errors as genai_errors

llm_client = instructor.from_provider(
    "google/gemini-2.5-flash",
    api_key=os.getenv("GEMINI_API_KEY"),
    async_client=True,
)

# Instructor's max_retries only re-asks on validation errors. Gemini also
# returns transient errors (429 rate limit, 503 "high demand") that succeed
# on a later attempt, so those are retried here with exponential backoff.
TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}
TRANSIENT_ATTEMPTS = 4
TRANSIENT_BASE_DELAY_S = 2.0


def is_transient_error(exc: BaseException | None) -> bool:
    """True if exc, or any exception it was raised from, is a retryable Gemini API error."""
    seen: set[int] = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if isinstance(exc, genai_errors.APIError) and exc.code in TRANSIENT_STATUS_CODES:
            return True
        exc = exc.__cause__ or exc.__context__
    return False


async def create_with_backoff(client, **kwargs):
    """client.chat.completions.create(**kwargs), retrying transient API errors."""
    for attempt in range(1, TRANSIENT_ATTEMPTS + 1):
        try:
            return await client.chat.completions.create(**kwargs)
        except Exception as e:
            if attempt == TRANSIENT_ATTEMPTS or not is_transient_error(e):
                raise
            delay = TRANSIENT_BASE_DELAY_S * 2 ** (attempt - 1) + random.uniform(0, 1)
            await asyncio.sleep(delay)
