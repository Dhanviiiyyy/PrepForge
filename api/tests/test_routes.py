"""
HTTP-level tests for the API routes. The database session, the auth
dependency and the LLM calls are replaced with fakes, so these run offline.
"""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

pytest.importorskip("fastapi.testclient")
from fastapi.testclient import TestClient  # noqa: E402

from app.api.v1 import grilling as grilling_routes  # noqa: E402
from app.api.v1 import resumes as resume_routes  # noqa: E402
from app.core.auth import get_current_user  # noqa: E402
from app.core.database import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas.grilling import (  # noqa: E402
    GeneratedQuestions, GrillingFeedback, GrillingQuestion, QuestionFeedback,
)
from app.schemas.resume import ExtractedResume, ProjectEntry  # noqa: E402

USER_ID = str(uuid.uuid4())


class FakeResult:
    def __init__(self, obj):
        self._obj = obj

    def scalar_one_or_none(self):
        return self._obj


class FakeSession:
    """Records what routes add and query; `lookup` is what the next query returns."""

    def __init__(self):
        self.added = []
        self.statements = []
        self.lookup = None
        self.commits = 0

    def add(self, obj):
        self.added.append(obj)

    async def execute(self, stmt):
        self.statements.append(str(stmt))
        return FakeResult(self.lookup)

    async def commit(self):
        self.commits += 1
        for obj in self.added:
            if getattr(obj, "id", None) is None:
                obj.id = uuid.uuid4()

    async def refresh(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()


@pytest.fixture
def db():
    return FakeSession()


@pytest.fixture
def client(db):
    async def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = lambda: USER_ID
    yield TestClient(app)
    app.dependency_overrides.clear()


def five_questions():
    return GeneratedQuestions(project_title="Chat Server", questions=[
        GrillingQuestion(question=f"Question {i}?", focus_area=a)
        for i, a in enumerate(["implementation detail", "design decision", "tradeoff",
                               "scalability", "debugging/testing"], 1)])


def stored_resume(projects):
    return SimpleNamespace(id=uuid.uuid4(), user_id=uuid.UUID(USER_ID),
                           extracted_data={"name": "Tara", "projects": projects})


PROJECT = {"title": "Chat Server", "description": "WebSocket rooms", "technologies": ["Redis"]}


# ---- health and auth ----

def test_health():
    assert TestClient(app).get("/health").json() == {"status": "ok"}


def test_requests_without_bearer_token_are_rejected():
    c = TestClient(app)
    r = c.post(f"/api/v1/grilling/start?resume_id={uuid.uuid4()}",
               headers={"Authorization": "Token abc"})
    assert r.status_code == 401


# ---- resume upload ----

def test_upload_extracts_and_stores_resume(client, db, sample_pdf, monkeypatch):
    extracted = ExtractedResume(name="Ishita Nair", projects=[
        ProjectEntry(title="Chat Server", description="d", technologies=["Redis"])])
    monkeypatch.setattr(resume_routes, "extract_structured_resume", AsyncMock(return_value=extracted))

    r = client.post("/api/v1/resumes/upload",
                    files={"file": ("cv.pdf", sample_pdf, "application/pdf")})

    assert r.status_code == 200, r.text
    body = r.json()
    assert body["name"] == "Ishita Nair" and body["projects"][0]["title"] == "Chat Server"
    stored = db.added[0]
    assert str(stored.user_id) == USER_ID and stored.extracted_data["name"] == "Ishita Nair"
    assert db.commits == 1


def test_upload_rejects_non_pdf(client, db):
    r = client.post("/api/v1/resumes/upload", files={"file": ("cv.png", b"\x89PNG", "image/png")})
    assert r.status_code == 400 and "Only PDF" in r.json()["detail"]
    assert db.added == []


def test_upload_reports_llm_failure_as_400(client, db, sample_pdf, monkeypatch):
    monkeypatch.setattr(resume_routes, "extract_structured_resume",
                        AsyncMock(side_effect=resume_routes.ResumeValidationError("LLM down")))
    r = client.post("/api/v1/resumes/upload", files={"file": ("cv.pdf", sample_pdf, "application/pdf")})
    assert r.status_code == 400 and db.added == []


# ---- grilling: start ----

def start(client, project_index=0):
    return client.post(f"/api/v1/grilling/start?resume_id={uuid.uuid4()}&project_index={project_index}")


def test_start_only_looks_up_the_callers_resumes(client, db):
    r = start(client)
    assert r.status_code == 404
    assert "resumes.user_id" in db.statements[0]


def test_start_generates_questions_for_chosen_project(client, db, monkeypatch):
    db.lookup = stored_resume([{"title": "Other", "description": "", "technologies": []}, PROJECT])
    gen = AsyncMock(return_value=five_questions())
    monkeypatch.setattr(grilling_routes, "generate_grilling_questions", gen)

    r = start(client, project_index=1)

    assert r.status_code == 200, r.text
    assert len(r.json()["questions"]) == 5
    assert gen.call_args.kwargs == {"project_title": "Chat Server",
                                    "project_description": "WebSocket rooms",
                                    "technologies": ["Redis"]}
    assert len(db.added[0].questions) == 5


def test_start_rejects_resume_without_projects(client, db):
    db.lookup = stored_resume([])
    r = start(client)
    assert r.status_code == 400 and "No projects" in r.json()["detail"]


@pytest.mark.parametrize("index", [1, 5, -1])
def test_start_rejects_out_of_range_project_index(client, db, index):
    db.lookup = stored_resume([PROJECT])
    assert start(client, project_index=index).status_code == 400


# ---- grilling: submit ----

def stored_session(feedback=None):
    return SimpleNamespace(id=uuid.uuid4(), user_id=uuid.UUID(USER_ID), project_title="Chat Server",
                           questions=[q.model_dump() for q in five_questions().questions],
                           answers=None, feedback=feedback)


def submit(client, answers):
    return client.post(f"/api/v1/grilling/{uuid.uuid4()}/submit", json={"answers": answers})


def test_submit_only_looks_up_the_callers_sessions(client, db):
    assert submit(client, ["a"] * 5).status_code == 404
    assert "grilling_sessions.user_id" in db.statements[0]


def test_submit_requires_one_answer_per_question(client, db):
    db.lookup = stored_session()
    r = submit(client, ["only one"])
    assert r.status_code == 400 and "Expected 5 answers" in r.json()["detail"]


def test_submit_cannot_be_repeated(client, db):
    db.lookup = stored_session(feedback={"overall_summary": "done"})
    assert submit(client, ["a"] * 5).status_code == 400


def test_submit_evaluates_and_saves(client, db, monkeypatch):
    session = stored_session()
    db.lookup = session
    feedback = GrillingFeedback(
        question_feedback=[QuestionFeedback(question=q["question"], user_answer="a",
                                            what_a_good_answer_includes="x", assessment="y")
                           for q in session.questions],
        overall_summary="Solid.")
    monkeypatch.setattr(grilling_routes, "evaluate_answers", AsyncMock(return_value=feedback))

    r = submit(client, ["a"] * 5)

    assert r.status_code == 200, r.text
    assert r.json()["feedback"]["overall_summary"] == "Solid."
    assert session.answers == ["a"] * 5 and session.feedback["overall_summary"] == "Solid."
