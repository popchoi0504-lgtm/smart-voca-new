# -*- coding: utf-8 -*-
# 2026-11-04 - smart-voca - 학습(오늘 할 것, 새 단어, 플래시카드)과 설정의 요청/응답 양식 (인터페이스 정의서 4.2·4.3)
# 파일 위치: src/backend/app/schemas/study.py
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, StrictInt, model_validator

from app.schemas.auth import UserOut

DAILY_NEW_LIMIT_MIN = 1
DAILY_NEW_LIMIT_MAX = 50
REVIEW_RATIO_PERCENT_MAX = 50  # 새 단어 진도를 늦추지 않도록 복습이 새 단어보다 많아지지 않게 한다
EXAM_QUESTION_COUNT_MAX = 50


class SettingsRequest(BaseModel):
    """설정 변경 요청. 바꾸고 싶은 칸만 보내면 되고, 안 보낸 칸은 그대로다. StrictInt: "15" 같은 문자나 true 는 받지 않고 정수만 받는다."""

    daily_new_limit: StrictInt | None = Field(default=None, ge=DAILY_NEW_LIMIT_MIN, le=DAILY_NEW_LIMIT_MAX)
    review_ratio_percent: StrictInt | None = Field(default=None, ge=0, le=REVIEW_RATIO_PERCENT_MAX)
    exam_question_count: StrictInt | None = Field(default=None, ge=1, le=EXAM_QUESTION_COUNT_MAX)
    exam_direction: Literal["en_to_ko", "ko_to_en", "mixed"] | None = None
    exam_format: Literal["short", "choice", "mixed"] | None = None

    @model_validator(mode="after")
    def require_something_to_change(self):
        """빈 요청이나 값이 null 인 칸은 받지 않는다(null 로 설정을 지우는 기능은 없다)."""
        if not self.model_fields_set:
            raise ValueError("바꿀 설정을 하나 이상 보내 주세요.")
        for name in self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"{name} 값이 비어 있습니다.")
        return self


class UserResponse(BaseModel):
    user: UserOut


class TodayResponse(BaseModel):
    today: date
    review_due_count: int
    new_target_count: int
    new_learned_today: int
    daily_new_limit: int
    plan_word_limit: int
    new_locked_by_plan: bool


class NewWordItem(BaseModel):
    """학습 카드용 단어. 공부용이라 영단어를 보낸다(퀴즈와 다름)."""

    word_id: int
    headword: str
    part_of_speech: str
    meaning_ko: str
    example_en: str
    example_ko: str
    frequency_rank: int


class NewWordsResponse(BaseModel):
    items: list[NewWordItem]


class FlashcardRequest(BaseModel):
    word_id: StrictInt = Field(ge=1)
    rating: Literal["dont_know", "unsure", "know"]


class FlashcardResponse(BaseModel):
    word_id: int
    sm2_quality: int
    interval_days: int
    next_review_date: date


class SessionCard(BaseModel):
    """오늘의 암기 카드 한 장. kind 로 새 단어인지 복습인지 알려 준다(N일차 진도 설계서 5장)."""

    word_id: int
    headword: str
    part_of_speech: str
    meaning_ko: str
    example_en: str
    example_ko: str
    frequency_rank: int
    kind: Literal["new", "review_recent", "review_wrong"]  # 새 단어 / 전날 단어 복습 / 자주 틀린 단어 복습
    day_number: int  # 이 단어가 속한 일차(지금의 하루 학습량 기준)


class SessionResponse(BaseModel):
    today: date
    current_day: int | None  # 아직 안 배운 단어가 있는 가장 앞 일차. 전부 배웠으면 None
    total_days: int
    learned_count: int
    total_count: int  # 요금제 범위 안의 전체 단어 수
    finished: bool
    daily_new_limit: int
    new_count: int
    review_count: int
    cards: list[SessionCard]
