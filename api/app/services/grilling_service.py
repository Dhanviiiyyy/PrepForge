# api/app/services/grilling_service.py

from app.core.llm import create_with_backoff, llm_client
from app.schemas.grilling import GeneratedQuestions, GrillingFeedback, QuestionFeedback


class GrillingError(Exception):
    """Raised when question generation or answer evaluation fails."""
    pass


QUESTION_GENERATION_PROMPT = """
You are a senior software engineer conducting a technical interview.
You are grilling a candidate on a specific project from their resume.
Your goal is to test whether they genuinely built and understand this project,
or just listed it without deep knowledge.

Generate exactly 5 probing technical questions. Each question should:
- Target a specific implementation detail, design decision, tradeoff, or edge case
- NOT be answerable with a generic textbook answer — it should require knowledge of THIS project
- Vary in focus_area across: implementation detail, design decision, tradeoff, scalability, debugging/testing

Project title: {project_title}
Project description: {project_description}
Technologies used: {technologies}
"""

EVALUATION_PROMPT = """
You are a senior software engineer evaluating a candidate's answers
to technical grilling questions about their project.

For each question, evaluate how well the answer demonstrates genuine
understanding of what they built. Be honest and specific — don't be
encouraging for its own sake. The goal is to help them improve.

Project: {project_title}

Questions and answers:
{qa_pairs}

For each question, provide:
- what_a_good_answer_includes: specific technical points a strong answer would mention
- assessment: one honest sentence on how well their answer showed genuine understanding

Then provide an overall_summary: 2-3 sentences on whether this person seems to
genuinely understand what they built, and the most important thing they should work on.
"""


async def generate_grilling_questions(
    project_title: str,
    project_description: str,
    technologies: list[str],
) -> GeneratedQuestions:
    try:
        result = await create_with_backoff(
            llm_client,
            response_model=GeneratedQuestions,
            max_retries=2,
            messages=[
                {
                    "role": "user",
                    "content": QUESTION_GENERATION_PROMPT.format(
                        project_title=project_title,
                        project_description=project_description,
                        technologies=", ".join(technologies) if technologies else "not specified",
                    ),
                }
            ],
        )
    except Exception as e:
        raise GrillingError(f"Failed to generate grilling questions: {e}")

    return result


async def evaluate_answers(
    project_title: str,
    questions: list[dict],
    answers: list[str],
) -> GrillingFeedback:
    qa_pairs = "\n\n".join([
        f"Q{i+1} [{q['focus_area']}]: {q['question']}\nAnswer: {answers[i]}"
        for i, q in enumerate(questions)
    ])

    try:
        result = await create_with_backoff(
            llm_client,
            response_model=GrillingFeedback,
            max_retries=2,
            messages=[
                {
                    "role": "user",
                    "content": EVALUATION_PROMPT.format(
                        project_title=project_title,
                        qa_pairs=qa_pairs,
                    ),
                }
            ],
        )
    except Exception as e:
        raise GrillingError(f"Failed to evaluate answers: {e}")

    return result