from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.api import Citation, Lang

QuestionId = Literal["business", "loan", "demand", "profit", "own", "repay"]


class Question(BaseModel):
    id: QuestionId
    text: str


class InterviewStart(BaseModel):
    questions: list[Question]
    has_costing: bool   # so the first screen can say what the practice will use
    orders: int


class AnswerIn(BaseModel):
    lang: Lang
    question_id: QuestionId
    answer: str = Field(min_length=1, max_length=1500)
    # Set when this answers the officer's follow-up: what was asked, and her first answer.
    follow_up: str | None = Field(default=None, max_length=300)
    first_answer: str | None = Field(default=None, max_length=1500)
    follow_ups_used: int = Field(default=0, ge=0, le=20)


class AnswerOut(BaseModel):
    follow_up: str | None         # the officer asks this next; feedback comes after it
    follow_up_line: str | None    # id of the fixed spoken line, None if the model worded it
    covered: list[str]
    no_loan: bool
    good: list[str]
    next_time: list[str]


class Answered(BaseModel):
    question_id: QuestionId
    covered: list[str] = Field(default_factory=list, max_length=5)
    no_loan: bool = False


class SummaryIn(BaseModel):
    lang: Lang
    answers: list[Answered] = Field(default_factory=list, max_length=6)


class Step(BaseModel):
    text: str
    to: str


class Papers(BaseModel):
    title: str
    summary: str
    citation: Citation


class SummaryOut(BaseModel):
    covered: int
    total: int
    practise_again: list[str]
    verdict: Literal["loss", "said_no", "unknown", "not_needed", "gap"]
    verdict_text: str
    goal_note: str | None
    stronger: list[Step]
    papers: Papers | None
