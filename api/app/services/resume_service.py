# api/app/services/resume_service.py
from app.core.llm import create_with_backoff, llm_client
from app.schemas.resume import ExtractedResume
from fastapi import UploadFile

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_CONTENT_TYPE = "application/pdf"
PDF_MAGIC_BYTES = b"%PDF"


class ResumeValidationError(Exception):
    """Raised when an uploaded resume fails validation."""
    pass


async def validate_resume_upload(file: UploadFile) -> bytes:
    """
    Validates an uploaded resume file.
    Returns the raw file bytes if valid, otherwise raises ResumeValidationError.
    """
    if file.content_type != ALLOWED_CONTENT_TYPE:
        raise ResumeValidationError(
            f"Invalid file type '{file.content_type}'. Only PDF files are accepted."
        )

    contents = await file.read()

    if len(contents) == 0:
        raise ResumeValidationError("Uploaded file is empty.")

    if len(contents) > MAX_FILE_SIZE_BYTES:
        raise ResumeValidationError(
            f"File too large. Maximum allowed size is {MAX_FILE_SIZE_BYTES // (1024*1024)}MB."
        )

    if not contents.startswith(PDF_MAGIC_BYTES):
        raise ResumeValidationError(
            "File content does not appear to be a valid PDF."
        )

    return contents


from pypdf import PdfReader
from pypdf.errors import PdfReadError
from io import BytesIO


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """
    Extracts text from PDF bytes.
    Raises ResumeValidationError if the PDF is corrupted, encrypted,
    or contains no extractable text (e.g. scanned/image-only PDFs).
    """
    try:
        reader = PdfReader(BytesIO(pdf_bytes))
    except PdfReadError:
        raise ResumeValidationError("Could not read PDF — file may be corrupted.")

    if reader.is_encrypted:
        raise ResumeValidationError("Password-protected PDFs are not supported.")

    text_parts = [page.extract_text() or "" for page in reader.pages]
    full_text = "\n".join(text_parts).strip()

    if not full_text:
        raise ResumeValidationError(
            "No readable text found in PDF. Scanned or image-only PDFs are not currently supported."
        )

    return full_text


EXTRACTION_PROMPT = """
You are extracting structured information from a resume.
Extract only information that is explicitly present in the text.
If a field is not present (e.g. no work experience), return an empty list — do not invent data.

Important distinction:
- "experience" should only include formal internships, jobs, or research/teaching assistantships
  (paid or technical roles with a company, lab, or academic department).
- "positions_of_responsibility" should include club, society, fest, or cell roles
  (e.g. coordinator, head, volunteer, member of student bodies) — these are NOT work experience.

Resume text:
{resume_text}
"""


async def extract_structured_resume(resume_text: str) -> ExtractedResume:
    """
    Sends extracted resume text to the LLM and returns a validated
    ExtractedResume object. Raises ResumeValidationError if the LLM
    fails to produce a valid structured response after retries.
    """
    try:
        result = await create_with_backoff(
            llm_client,
            response_model=ExtractedResume,
            max_retries=2,
            messages=[
                {
                    "role": "user",
                    "content": EXTRACTION_PROMPT.format(resume_text=resume_text),
                }
            ],
        )
    except Exception as e:
        raise ResumeValidationError(f"Failed to extract structured resume data: {e}")

    return result

