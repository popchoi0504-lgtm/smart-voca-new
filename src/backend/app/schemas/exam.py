# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 시험(시작·제출·결과·이력)의 요청/응답 양식 (시험 설계서 6장, 이슈 #25)
# 파일 위치: src/backend/app/schemas/exam.py
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, StrictInt

EXAM_MAX_QUESTIONS = 50
ANSWER_MAX_LENGTH = 200

Direction = Literal["en_to_ko", "ko_to_en", "mixed"]
Format = Literal["short", "choice", "mixed"]
Scope = Literal["my", "learned", "all"]


class ExamCreateRequest(BaseModel):
    question_count: StrictInt = Field(default=10, ge=1, le=EXAM_MAX_QUESTIONS)
    direction: Direction = "mixed"
    format: Format = "mixed"
    scope: Scope = "all"


class ExamQuestion(BaseModel):
    """시험 중에 화면으로 나가는 문제. 정답 필드가 없다: 이 양식에 없어서 실수로도 나갈 수 없다."""

    item_id: int
    position: int
    direction: Literal["en_to_ko", "ko_to_en"]
    format: Literal["short", "choice"]
    prompt: str  # 영→한이면 영단어, 한→영이면 뜻
    choices: list[str] | None  # 4지선다일 때만


class ExamStartResponse(BaseModel):
    exam_id: int
    requested_count: int
    question_count: int  # 실제로 출제한 수(단어가 모자라면 요청보다 적다)
    notice: str | None
    items: list[ExamQuestion]


class ExamAnswerIn(BaseModel):
    item_id: StrictInt
    answer: str | None = Field(default=None, max_length=ANSWER_MAX_LENGTH)


class ExamSubmitRequest(BaseModel):
    answers: list[ExamAnswerIn] = Field(max_length=EXAM_MAX_QUESTIONS)


class ExamResultItem(BaseModel):
    position: int
    direction: Literal["en_to_ko", "ko_to_en"]
    format: Literal["short", "choice"]
    prompt: str
    choices: list[str] | None
    user_answer: str | None
    correct_answer: str
    is_correct: bool


class ExamResultResponse(BaseModel):
    exam_id: int
    question_count: int
    correct_count: int
    score: int
    finished_at: datetime
    items: list[ExamResultItem]


class ExamSummary(BaseModel):
    exam_id: int
    exam_date: date
    finished_at: datetime
    question_count: int
    correct_count: int
    score: int
    direction: Direction
    format: Format
    scope: Scope


class ExamListResponse(BaseModel):
    total_count: int
    page: int
    page_size: int
    items: list[ExamSummary]
