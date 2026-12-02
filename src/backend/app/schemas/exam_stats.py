# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 시험 통계(성적 추이·자주 틀리는 단어)의 응답 양식 (시험 통계 설계서 3장, 이슈 #26)
# 파일 위치: src/backend/app/schemas/exam_stats.py
from datetime import date
from typing import Literal

from pydantic import BaseModel


class ExamRoundItem(BaseModel):
    round: int  # 내 전체 시험 중 몇 번째
    exam_id: int
    exam_date: date
    correct_count: int
    question_count: int
    accuracy: int  # 정답률 0~100


class ExamDailyItem(BaseModel):
    date: date
    exam_count: int
    correct_count: int
    question_count: int
    accuracy: int  # 그날 정답 수 합 ÷ 문제 수 합


class ExamTrendResponse(BaseModel):
    total_exam_count: int  # 끝난 시험 전체 개수(rounds 에는 최근 일부만 담긴다)
    rounds: list[ExamRoundItem]
    daily: list[ExamDailyItem]


class WrongWordItem(BaseModel):
    source: Literal["word", "my_word"]
    word_ref_id: int
    headword: str
    meaning_ko: str
    attempts: int
    wrong_count: int
    wrong_rate: int  # 오답률 0~100


class WrongWordsResponse(BaseModel):
    items: list[WrongWordItem]
