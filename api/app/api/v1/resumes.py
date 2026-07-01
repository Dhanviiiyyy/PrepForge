# api/app/api/v1/resumes.py

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.resume import Resume
from app.schemas.resume import ExtractedResume, ResumeUploadComplete
from app.services.resume_service import (
    validate_resume_upload,
    extract_text_from_pdf,
    extract_structured_resume,
    ResumeValidationError,
)

router = APIRouter(prefix="/resumes", tags=["resumes"])


@router.post("/upload", response_model=ResumeUploadComplete)
async def upload_resume(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
):
    try:
        contents = await validate_resume_upload(file)
        extracted_text = extract_text_from_pdf(contents)
        structured_resume = await extract_structured_resume(extracted_text)
    except ResumeValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))

    resume_record = Resume(
        user_id=user_id,
        filename=file.filename,
        extracted_data=structured_resume.model_dump(),
    )
    db.add(resume_record)
    await db.commit()

    return ResumeUploadComplete(
    id=str(resume_record.id),
    filename=file.filename,
    name=structured_resume.name,
    projects=structured_resume.projects,
)
    