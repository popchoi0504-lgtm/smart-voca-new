# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - exams(시험 1회)·exam_items(시험 문항 1개) 표 모델 (시험 설계서 3장, 이슈 #25, VOCA-FR-021~026)
# 파일 위치: src/backend/app/models/exam.py
from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.timeutil import now_utc
from app.models.base import Base, BigIntId, UtcDateTime


class Exam(Base):
    """시험 한 번. 끝까지 제출해야 status 가 done 이 되고, 통계에는 done 인 시험만 쓴다."""

    __tablename__ = "exams"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))

    # 사용자가 시작할 때 고른 값(문항별 실제 방향·형식은 exam_items 에 따로 남는다)
    question_count: Mapped[int] = mapped_column(SmallInteger)
    direction: Mapped[str] = mapped_column(Text)  # en_to_ko / ko_to_en / mixed
    format: Mapped[str] = mapped_column(Text)  # short / choice / mixed
    scope: Mapped[str] = mapped_column(Text)  # my / learned / all

    status: Mapped[str] = mapped_column(Text, default="in_progress")  # in_progress / done
    correct_count: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)  # 채점 뒤에 채워진다
    score: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)  # 0~100

    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), default=now_utc)
    finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime(), nullable=True)
    exam_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # 제출한 한국 날짜(날짜별 정답률용, DD-8)

    __table_args__ = (
        Index("ix_exams_user_id_status_finished_at", "user_id", "status", "finished_at"),
        CheckConstraint("question_count BETWEEN 1 AND 50", name="question_count_range"),
        CheckConstraint("direction IN ('en_to_ko', 'ko_to_en', 'mixed')", name="direction_allowed"),
        CheckConstraint("format IN ('short', 'choice', 'mixed')", name="format_allowed"),
        CheckConstraint("scope IN ('my', 'learned', 'all')", name="scope_allowed"),
        CheckConstraint("status IN ('in_progress', 'done')", name="status_allowed"),
        CheckConstraint("score IS NULL OR score BETWEEN 0 AND 100", name="score_range"),
    )


class ExamItem(Base):
    """시험 문항 한 개. 정답·보기·단어 뜻을 문제 낼 당시 그대로 복사해 두어, 단어를 나중에 지우거나 고쳐도 기록이 남는다."""

    __tablename__ = "exam_items"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    exam_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("exams.id", ondelete="CASCADE"))
    # 통계 조회를 빠르게 하려고 응시자를 한 번 더 적어 둔다
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(SmallInteger)  # 몇 번 문제인지(1부터)

    # 어느 단어인지: 출처 + 번호. 단어를 지워도 남아야 하므로 외래 키(FK)를 일부러 걸지 않는다
    source: Mapped[str] = mapped_column(Text)  # word(공용) / my_word(내 단어)
    word_ref_id: Mapped[int] = mapped_column(Integer)
    headword: Mapped[str] = mapped_column(Text)  # 문제 낼 당시의 영단어
    meaning_ko: Mapped[str] = mapped_column(Text)  # 문제 낼 당시의 뜻

    direction: Mapped[str] = mapped_column(Text)  # 이 문항의 실제 방향: en_to_ko / ko_to_en
    format: Mapped[str] = mapped_column(Text)  # 이 문항의 실제 형식: short / choice
    choices: Mapped[str | None] = mapped_column(Text, nullable=True)  # 4지선다 보기 4개(JSON 글자). 단답형은 비어 있음
    correct_answer: Mapped[str] = mapped_column(Text)

    user_answer: Mapped[str | None] = mapped_column(Text, nullable=True)  # 안 풀었으면 비어 있음
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # 채점 전에는 비어 있음
    answered_at: Mapped[datetime | None] = mapped_column(UtcDateTime(), nullable=True)

    __table_args__ = (
        Index("ix_exam_items_exam_id_position", "exam_id", "position", unique=True),
        # "이 단어를 내가 몇 번 풀고 몇 번 틀렸나" 계산(출제 가중치·자주 틀리는 단어)을 빠르게 한다
        Index("ix_exam_items_user_id_source_word_ref_id", "user_id", "source", "word_ref_id"),
        CheckConstraint("position >= 1", name="position_positive"),
        CheckConstraint("source IN ('word', 'my_word')", name="source_allowed"),
        CheckConstraint("direction IN ('en_to_ko', 'ko_to_en')", name="direction_allowed"),
        CheckConstraint("format IN ('short', 'choice')", name="format_allowed"),
        # 4지선다는 보기가 있어야 하고, 단답형은 보기가 없어야 한다
        CheckConstraint("(format = 'choice') = (choices IS NOT NULL)", name="choices_match_format"),
    )
