import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.schemas.grilling import GeneratedQuestions, GrillingFeedback, GrillingQuestion
from app.schemas.resume import ExtractedResume
from app.services import grilling_service, resume_service


def fake_llm(monkeypatch, module, *, returns=None, raises=None):
    create = AsyncMock(return_value=returns, side_effect=raises)
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(module, "llm_client", client)
    return create


def prompt_of(create: AsyncMock) -> str:
    return create.call_args.kwargs["messages"][0]["content"]


def test_extraction_sends_resume_text_and_schema(monkeypatch):
    create = fake_llm(monkeypatch, resume_service, returns=ExtractedResume(name="Tara Rao"))
    out = asyncio.run(resume_service.extract_structured_resume("RESUME TEXT 123"))
    assert out.name == "Tara Rao"
    assert create.call_args.kwargs["response_model"] is ExtractedResume
    assert create.call_args.kwargs["max_retries"] == 2
    assert "RESUME TEXT 123" in prompt_of(create)


def test_extraction_prompt_separates_experience_from_club_roles(monkeypatch):
    create = fake_llm(monkeypatch, resume_service, returns=ExtractedResume(name="x"))
    asyncio.run(resume_service.extract_structured_resume("text"))
    prompt = prompt_of(create)
    assert "positions_of_responsibility" in prompt and "NOT work experience" in prompt


def test_extraction_failure_becomes_validation_error(monkeypatch):
    fake_llm(monkeypatch, resume_service, raises=RuntimeError("quota exceeded"))
    with pytest.raises(resume_service.ResumeValidationError, match="quota exceeded"):
        asyncio.run(resume_service.extract_structured_resume("text"))


def test_question_prompt_includes_project_details(monkeypatch):
    generated = GeneratedQuestions(project_title="P", questions=[
        GrillingQuestion(question="Why?", focus_area="design decision")])
    create = fake_llm(monkeypatch, grilling_service, returns=generated)
    asyncio.run(grilling_service.generate_grilling_questions("Chat Server", "WebSocket rooms", ["Redis", "Node.js"]))
    prompt = prompt_of(create)
    assert "Chat Server" in prompt and "WebSocket rooms" in prompt and "Redis, Node.js" in prompt


def test_question_prompt_handles_missing_technologies(monkeypatch):
    create = fake_llm(monkeypatch, grilling_service,
                      returns=GeneratedQuestions(project_title="P", questions=[]))
    asyncio.run(grilling_service.generate_grilling_questions("P", "d", []))
    assert "not specified" in prompt_of(create)


def test_evaluation_pairs_each_answer_with_its_question(monkeypatch):
    create = fake_llm(monkeypatch, grilling_service,
                      returns=GrillingFeedback(question_feedback=[], overall_summary="ok"))
    questions = [{"question": "Why Redis?", "focus_area": "design decision"},
                 {"question": "How do you test it?", "focus_area": "debugging/testing"}]
    asyncio.run(grilling_service.evaluate_answers("Chat", questions, ["For pub/sub.", "Load tests."]))
    prompt = prompt_of(create)
    assert "Q1 [design decision]: Why Redis?\nAnswer: For pub/sub." in prompt
    assert "Q2 [debugging/testing]: How do you test it?\nAnswer: Load tests." in prompt


def test_grilling_failures_become_grilling_error(monkeypatch):
    fake_llm(monkeypatch, grilling_service, raises=TimeoutError("slow"))
    with pytest.raises(grilling_service.GrillingError):
        asyncio.run(grilling_service.generate_grilling_questions("P", "d", []))
