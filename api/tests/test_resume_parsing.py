import asyncio
from io import BytesIO

import pytest
from pypdf import PdfWriter

from app.services.resume_service import (
    MAX_FILE_SIZE_BYTES,
    ResumeValidationError,
    extract_text_from_pdf,
    validate_resume_upload,
)
from benchmark.scoring import text_coverage


class FakeUpload:
    """Minimal stand-in for fastapi.UploadFile."""

    def __init__(self, data: bytes, content_type: str = "application/pdf"):
        self._data = data
        self.content_type = content_type

    async def read(self) -> bytes:
        return self._data


def validate(data: bytes, content_type: str = "application/pdf") -> bytes:
    return asyncio.run(validate_resume_upload(FakeUpload(data, content_type)))


def blank_pdf(password: str | None = None) -> bytes:
    w = PdfWriter()
    w.add_blank_page(width=200, height=200)
    if password:
        w.encrypt(password)
    buf = BytesIO()
    w.write(buf)
    return buf.getvalue()


# ---- upload validation ----

def test_valid_pdf_passes(sample_pdf):
    assert validate(sample_pdf) == sample_pdf


@pytest.mark.parametrize("ctype", ["image/png", "application/msword", "text/plain"])
def test_rejects_wrong_content_type(sample_pdf, ctype):
    with pytest.raises(ResumeValidationError, match="Only PDF"):
        validate(sample_pdf, ctype)


def test_rejects_empty_file():
    with pytest.raises(ResumeValidationError, match="empty"):
        validate(b"")


def test_rejects_oversized_file():
    with pytest.raises(ResumeValidationError, match="too large"):
        validate(b"%PDF" + b"0" * MAX_FILE_SIZE_BYTES)


def test_rejects_non_pdf_bytes_with_pdf_content_type():
    with pytest.raises(ResumeValidationError, match="valid PDF"):
        validate(b"PK\x03\x04 this is a zip file")


# ---- text extraction ----

def test_extracts_text_from_every_benchmark_layout(all_samples):
    layouts = set()
    for meta, pdf, truth in all_samples:
        text = extract_text_from_pdf(pdf)
        assert text_coverage(text, truth) == 1.0, meta["id"]
        layouts.add(meta["layout"])
    assert layouts == {"classic", "two_column", "compact", "table"}


def test_rejects_corrupted_pdf():
    with pytest.raises(ResumeValidationError, match="corrupted"):
        extract_text_from_pdf(b"%PDF-1.4 this is not really a pdf")


def test_rejects_password_protected_pdf():
    with pytest.raises(ResumeValidationError, match="Password"):
        extract_text_from_pdf(blank_pdf(password="secret"))


def test_rejects_pdf_without_text():
    with pytest.raises(ResumeValidationError, match="No readable text"):
        extract_text_from_pdf(blank_pdf())
