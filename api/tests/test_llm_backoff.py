import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from google.genai import errors as genai_errors

from app.core import llm


def api_error(code: int) -> genai_errors.APIError:
    cls = genai_errors.ServerError if code >= 500 else genai_errors.ClientError
    return cls(code, {"error": {"code": code, "message": "x", "status": "X"}})


def wrapped(inner: Exception) -> Exception:
    # Instructor re-raises API failures as its own exception, chained with `from`.
    try:
        raise RuntimeError("instructor wrapper") from inner
    except RuntimeError as e:
        return e


def client_with(create: AsyncMock):
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    sleep = AsyncMock()
    monkeypatch.setattr(llm.asyncio, "sleep", sleep)
    return sleep


@pytest.mark.parametrize("code", [429, 500, 503])
def test_transient_errors_are_detected_through_wrapping(code):
    assert llm.is_transient_error(api_error(code))
    assert llm.is_transient_error(wrapped(api_error(code)))


@pytest.mark.parametrize("exc", [api_error(400), api_error(403), ValueError("bad"), None])
def test_other_errors_are_not_transient(exc):
    assert not llm.is_transient_error(exc)


def test_transient_error_is_retried_until_success(no_sleep):
    create = AsyncMock(side_effect=[wrapped(api_error(503)), wrapped(api_error(503)), "ok"])
    out = asyncio.run(llm.create_with_backoff(client_with(create), response_model=None, max_retries=2))
    assert out == "ok"
    assert create.await_count == 3
    assert no_sleep.await_count == 2
    assert create.call_args.kwargs == {"response_model": None, "max_retries": 2}


def test_gives_up_after_max_attempts():
    create = AsyncMock(side_effect=api_error(503))
    with pytest.raises(genai_errors.ServerError):
        asyncio.run(llm.create_with_backoff(client_with(create)))
    assert create.await_count == llm.TRANSIENT_ATTEMPTS


def test_non_transient_error_is_not_retried(no_sleep):
    create = AsyncMock(side_effect=api_error(400))
    with pytest.raises(genai_errors.ClientError):
        asyncio.run(llm.create_with_backoff(client_with(create)))
    assert create.await_count == 1
    assert no_sleep.await_count == 0
