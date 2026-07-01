# api/app/schemas/grilling.py

from uuid import UUID
from pydantic import BaseModel, Field


class GrillingQuestion(BaseModel):
    question: str
    focus_area: str = Field(
        description="The specific aspect being tested, e.g. 'design decision', 'implementation detail', 'tradeoff', 'scalability', 'debugging approach'."
    )


class GeneratedQuestions(BaseModel):
    project_title: str
    questions: list[GrillingQuestion] = Field(
        description="Exactly 5 technical grilling questions about this project."
    )


class AnswerSubmission(BaseModel):
    answers: list[str] = Field(
        description="User's answers in the same order as the questions."
    )


class QuestionFeedback(BaseModel):
    question: str
    user_answer: str
    what_a_good_answer_includes: str = Field(
        description="Specific technical points, tradeoffs, or details a strong answer would have included."
    )
    assessment: str = Field(
        description="One concise sentence on how well the user's answer demonstrated genuine understanding."
    )


class GrillingFeedback(BaseModel):
    question_feedback: list[QuestionFeedback]
    overall_summary: str = Field(
        description="2-3 sentences: does this person seem to genuinely understand what they built, and what should they focus on improving?"
    )


class GrillingSessionResponse(BaseModel):
    session_id: UUID
    project_title: str
    questions: list[GrillingQuestion]


class GrillingFeedbackResponse(BaseModel):
    session_id: UUID
    feedback: GrillingFeedback