# api/app/schemas/resume.py

from pydantic import BaseModel, Field


class ResumeUploadResponse(BaseModel):
    filename: str
    size_bytes: int
    content_type: str
    message: str


class EducationEntry(BaseModel):
    institution: str
    degree: str
    year: str | None = None
    cgpa: str | None = None


class ProjectEntry(BaseModel):
    title: str
    description: str = Field(
        description="A concise 1-2 sentence summary of what the project does."
    )
    technologies: list[str] = Field(default_factory=list)


class ExperienceEntry(BaseModel):
    company: str
    role: str
    duration: str | None = None
    description: str
    
class PositionEntry(BaseModel):
    organization: str
    role: str
    duration: str | None = None


class ExtractedResume(BaseModel):
    name: str
    email: str | None = None
    phone: str | None = None
    education: list[EducationEntry] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    projects: list[ProjectEntry] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    positions_of_responsibility: list[PositionEntry] = Field(default_factory=list)
    
class ResumeUploadComplete(BaseModel):
    id: str
    filename: str
    name: str | None = None
    projects: list[ProjectEntry] = Field(default_factory=list)