# api/app/api/v1/grilling.py

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.grilling import GrillingSession
from app.models.resume import Resume
from app.schemas.grilling import (
    AnswerSubmission,
    GrillingFeedbackResponse,
    GrillingSessionResponse,
)
from app.services.grilling_service import (
    GrillingError,
    evaluate_answers,
    generate_grilling_questions,
)

router = APIRouter(prefix="/grilling", tags=["grilling"])


@router.post("/start", response_model=GrillingSessionResponse)
async def start_grilling_session(
    resume_id: UUID,
    project_index: int = 0,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
):
    # Fetch the resume, verify it belongs to the authenticated user
    result = await db.execute(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == UUID(user_id),
        )
    )
    resume = result.scalar_one_or_none()

    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found.")

    projects = resume.extracted_data.get("projects", [])

    if not projects:
        raise HTTPException(
            status_code=400,
            detail="No projects found in this resume. Upload a resume with projects listed.",
        )

    if project_index < 0 or project_index >= len(projects):
        raise HTTPException(
            status_code=400,
            detail=f"project_index {project_index} out of range. Resume has {len(projects)} project(s).",
        )

    project = projects[project_index]

    try:
        generated = await generate_grilling_questions(
            project_title=project.get("title", "Untitled Project"),
            project_description=project.get("description", ""),
            technologies=project.get("technologies", []),
        )
    except GrillingError as e:
        raise HTTPException(status_code=500, detail=str(e))

    session = GrillingSession(
        user_id=UUID(user_id),
        resume_id=resume_id,
        project_title=generated.project_title,
        questions=[q.model_dump() for q in generated.questions],
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    return GrillingSessionResponse(
        session_id=session.id,
        project_title=session.project_title,
        questions=generated.questions,
    )


@router.post("/{session_id}/submit", response_model=GrillingFeedbackResponse)
async def submit_answers(
    session_id: UUID,
    submission: AnswerSubmission,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
):
    # Fetch session, verify ownership
    result = await db.execute(
        select(GrillingSession).where(
            GrillingSession.id == session_id,
            GrillingSession.user_id == UUID(user_id),
        )
    )
    session = result.scalar_one_or_none()

    if session is None:
        raise HTTPException(status_code=404, detail="Session not found.")

    if session.feedback is not None:
        raise HTTPException(
            status_code=400,
            detail="This session has already been submitted.",
        )

    if len(submission.answers) != len(session.questions):
        raise HTTPException(
            status_code=400,
            detail=f"Expected {len(session.questions)} answers, got {len(submission.answers)}.",
        )

    try:
        feedback = await evaluate_answers(
            project_title=session.project_title,
            questions=session.questions,
            answers=submission.answers,
        )
    except GrillingError as e:
        raise HTTPException(status_code=500, detail=str(e))

    session.answers = submission.answers
    session.feedback = feedback.model_dump()
    await db.commit()

    return GrillingFeedbackResponse(
        session_id=session.id,
        feedback=feedback,
    )