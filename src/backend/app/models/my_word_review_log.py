# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - my_word_review_logs 표(내 단어 암기 이력: 누가·언제·어느 단어·몇 일차) 모델 (N일차 진도 설계서 4장, 이슈 #27, VOCA-FR-014)
# 파일 위치: src/backend/app/models/my_word_review_log.py
from datetime import date, datetime

from sqlalchemy import BigInteger, CheckConstraint, Date, ForeignKey, Index, Integer, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.timeutil import now_utc
from app.models.base import Base, BigIntId, UtcDateTime


class MyWordReviewLog(Base):
    """내 단어를 한 번 암기(평가)할 때마다 행 하나가 추가된다. 고치거나 지우지 않는다(이력).

    공용 단어의 review_logs 와 같은 역할이다. 내 단어를 지워도 기록이 남도록 단어를 FK 없이 번호와 글자로 복사해 둔다.
    """

    __tablename__ = "my_word_review_logs"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    # 탈퇴하면 함께 지워지게 하려고 CASCADE 를 걸지만, 탈퇴는 회원 행을 지우지 않으므로 서비스가 직접 지운다(profile_service)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))

    my_word_id: Mapped[int] = mapped_column(Integer)  # 내 단어의 번호. FK 를 걸지 않아 단어를 지워도 남는다
    headword: Mapped[str] = mapped_column(Text)  # 암기할 당시의 영단어(복사본)

    result: Mapped[str] = mapped_column(Text)  # dont_know / unsure / know
    # 그 단어가 속한 일차(기록할 당시의 하루 학습량 기준, 한 번 적으면 바뀌지 않는다)
    day_number: Mapped[int] = mapped_column(SmallInteger)
    sm2_quality: Mapped[int] = mapped_column(SmallInteger)  # SM-2 에 반영한 점수

    reviewed_at: Mapped[datetime] = mapped_column(UtcDateTime(), default=now_utc)
    study_date: Mapped[date] = mapped_column(Date)  # 학습한 한국 날짜

    __table_args__ = (
        Index("ix_my_word_review_logs_user_id_study_date", "user_id", "study_date"),
        Index("ix_my_word_review_logs_user_id_my_word_id", "user_id", "my_word_id"),
        CheckConstraint("result IN ('dont_know', 'unsure', 'know')", name="result_allowed"),
        CheckConstraint("day_number >= 1", name="day_number_positive"),
        CheckConstraint("sm2_quality BETWEEN 0 AND 5", name="sm2_quality_range"),
    )
