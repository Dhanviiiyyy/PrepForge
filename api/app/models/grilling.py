# api/app/models/grilling.py

import uuid
from datetime import datetime

from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB

from app.models.user import Base


class GrillingSession(Base):
    __tablename__ = "grilling_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("resumes.id"), nullable=False)
    project_title = Column(String, nullable=False)
    questions = Column(JSONB, nullable=False)
    answers = Column(JSONB, nullable=True)       # null until submitted
    feedback = Column(JSONB, nullable=True)      # null until submitted
    created_at = Column(DateTime, default=datetime.utcnow)