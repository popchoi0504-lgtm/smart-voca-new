# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 내 단어의 N일차 진도 현황, 오늘의 암기 세션(새 단어 + 복습 섞기) (이슈 #27, VOCA-FR-011·013·014·031, N일차 진도 설계서 2·5장)
# 파일 위치: src/backend/app/services/my_word_day_service.py
from random import Random

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.timeutil import now_utc, to_kst
from app.core_logic.day_plan import (
    DaySummary, day_of_position, interleave, mix_review_words, review_slots, summarize,
)
from app.models.my_word import MyWord
from app.models.my_word_review_log import MyWordReviewLog
from app.models.user import User
from app.schemas.my_word import MyWordProgressResponse, MyWordSessionCard, MyWordSessionResponse

STUDY_SIZE = 20  # 한 번에 공부하는 분량 상한(기존 내 단어 공부와 같음)
REVIEW_CANDIDATE_LIMIT = 50


def _positions(db: Session, user: User) -> dict[int, int]:
    """내 단어의 순서: 등록한 순서(id 순서)대로 1, 2, 3… (일차 계산의 기준)."""
    ids = db.scalars(select(MyWord.id).where(MyWord.user_id == user.id).order_by(MyWord.id)).all()
    return {word_id: order for order, word_id in enumerate(ids, start=1)}


def get_day_summary(db: Session, user: User) -> DaySummary:
    """내 단어 진도 현황. 아직 안 배운 단어 = last_reviewed_at 이 비어 있는 단어(설계서 2장)."""
    positions = _positions(db, user)
    learned_ids = db.scalars(
        select(MyWord.id).where(MyWord.user_id == user.id, MyWord.last_reviewed_at.is_not(None))
    ).all()
    return summarize([positions[word_id] for word_id in learned_ids], len(positions), user.daily_new_limit)


def get_progress(db: Session, user: User) -> MyWordProgressResponse:
    summary = get_day_summary(db, user)
    return MyWordProgressResponse(
        current_day=summary.current_day, total_days=summary.total_days, learned_count=summary.learned_count,
        total_count=summary.total_count, finished=summary.finished,
    )


def _learned_today_count(db: Session, user: User, today) -> int:
    """오늘 처음 배운 내 단어 수(첫 이력의 날짜가 오늘인 단어). 오늘 목표에서 빼려고 센다."""
    first_dates = db.execute(
        select(MyWordReviewLog.my_word_id, func.min(MyWordReviewLog.study_date))
        .where(MyWordReviewLog.user_id == user.id).group_by(MyWordReviewLog.my_word_id)
    ).all()
    return sum(1 for _, first_date in first_dates if first_date == today)


def _reviewed_today_ids(db: Session, user: User, today) -> set[int]:
    return set(db.scalars(
        select(MyWordReviewLog.my_word_id).distinct().where(MyWordReviewLog.user_id == user.id, MyWordReviewLog.study_date == today)
    ))


def _previous_study_day_ids(db: Session, user: User, today) -> list[int]:
    """"전날 외운 단어": 오늘 이전에 처음 배운 가장 최근 날에 처음 배운 내 단어들(남아 있는 것만)."""
    first_dates = db.execute(
        select(MyWordReviewLog.my_word_id, func.min(MyWordReviewLog.study_date))
        .where(MyWordReviewLog.user_id == user.id).group_by(MyWordReviewLog.my_word_id)
    ).all()
    earlier = [(word_id, day) for word_id, day in first_dates if day < today]
    if not earlier:
        return []
    last_day = max(day for _, day in earlier)
    ids = sorted(word_id for word_id, day in earlier if day == last_day)
    alive = set(db.scalars(select(MyWord.id).where(MyWord.user_id == user.id, MyWord.id.in_(ids))))
    return [word_id for word_id in ids if word_id in alive]


def _frequently_wrong_ids(db: Session, user: User) -> list[int]:
    """"자주 틀린 단어": 내 단어에는 시험·퀴즈가 없으므로 암기에서 '몰랐음'을 많이 고른 순(남아 있는 단어만)."""
    rows = db.execute(
        select(MyWordReviewLog.my_word_id, func.count())
        .where(MyWordReviewLog.user_id == user.id, MyWordReviewLog.result == "dont_know")
        .group_by(MyWordReviewLog.my_word_id)
    ).all()
    if not rows:
        return []
    counts = dict(rows)
    alive = set(db.scalars(select(MyWord.id).where(MyWord.user_id == user.id, MyWord.id.in_(counts))))
    ranked = sorted(alive, key=lambda word_id: (-counts[word_id], word_id))
    return ranked[:REVIEW_CANDIDATE_LIMIT]


def get_session(db: Session, user: User, rng: Random | None = None) -> MyWordSessionResponse:
    """내 단어의 오늘의 암기 세션: 아직 안 배운 단어(등록 순서)에 복습 단어(전날 + 자주 몰랐던)를 섞는다."""
    rng = rng or Random()
    today = to_kst(now_utc()).date()
    per_day = user.daily_new_limit
    positions = _positions(db, user)

    remaining_target = max(0, per_day - _learned_today_count(db, user, today))
    new_limit = min(remaining_target, STUDY_SIZE)
    new_words = db.scalars(
        select(MyWord).where(MyWord.user_id == user.id, MyWord.last_reviewed_at.is_(None)).order_by(MyWord.id).limit(new_limit)
    ).all() if new_limit > 0 else []
    new_cards = [
        MyWordSessionCard(my_word_id=w.id, headword=w.headword, meaning_ko=w.meaning_ko, kind="new",
                          day_number=day_of_position(positions[w.id], per_day))
        for w in new_words
    ]

    reviewed_today = _reviewed_today_ids(db, user, today)
    recent_ids = [i for i in _previous_study_day_ids(db, user, today) if i not in reviewed_today]
    wrong_ids = [i for i in _frequently_wrong_ids(db, user) if i not in reviewed_today]
    slots = review_slots(min(per_day, STUDY_SIZE), user.review_ratio_percent / 100, len(set(recent_ids) | set(wrong_ids)))
    chosen_ids = mix_review_words(recent_ids, wrong_ids, slots, rng)
    recent_set = set(recent_ids)
    words = {w.id: w for w in db.scalars(select(MyWord).where(MyWord.id.in_(chosen_ids)))}
    review_cards = [
        MyWordSessionCard(
            my_word_id=word_id, headword=words[word_id].headword, meaning_ko=words[word_id].meaning_ko,
            kind="review_recent" if word_id in recent_set else "review_wrong",
            day_number=day_of_position(positions[word_id], per_day),
        )
        for word_id in chosen_ids
    ]

    summary = get_day_summary(db, user)
    return MyWordSessionResponse(
        today=today, current_day=summary.current_day, total_days=summary.total_days, learned_count=summary.learned_count,
        total_count=summary.total_count, finished=summary.finished, daily_new_limit=per_day,
        new_count=len(new_cards), review_count=len(review_cards), cards=interleave(new_cards, review_cards, rng),
    )
