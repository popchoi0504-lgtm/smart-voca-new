# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 공용 단어의 N일차 진도 현황, 오늘의 암기 세션(새 단어 + 복습 섞기), 복습 카드 평가 (이슈 #27, VOCA-FR-011·013·014·031)
# 파일 위치: src/backend/app/services/day_session_service.py (N일차 진도 설계서 2·3·5장)
import logging
from datetime import datetime, time, timedelta
from random import Random

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.timeutil import KST, now_utc, to_kst
from app.core_logic.day_plan import (
    DaySummary, day_of_position, interleave, mix_review_words, review_slots, summarize,
)
from app.core_logic.quality import flashcard_quality
from app.core_logic.sm2 import Sm2State, calculate_next
from app.models.exam import Exam, ExamItem
from app.models.review_log import ReviewLog
from app.models.user import User
from app.models.user_word import UserWord
from app.models.word import Word
from app.schemas.study import FlashcardResponse, SessionCard, SessionResponse
from app.services import study_service

logger = logging.getLogger("smart_voca.day_session")

REVIEW_CANDIDATE_LIMIT = 50  # 자주 틀린 단어 후보는 상위 이만큼만 본다


def get_day_summary(db: Session, user: User) -> DaySummary:
    """진도 현황. 요금제 범위 안의 단어를 순위 순서로 하루 학습량씩 잘라 일차를 만든다. 저장하지 않고 매번 계산한다."""
    plan_limit = study_service.get_plan_word_limit(db, user, now_utc())
    total_count = db.scalar(select(func.count()).select_from(Word).where(Word.frequency_rank <= plan_limit)) or 0
    learned_ranks = db.scalars(
        select(Word.frequency_rank).join(UserWord, UserWord.word_id == Word.id)
        .where(UserWord.user_id == user.id, Word.frequency_rank <= plan_limit)
    ).all()
    return summarize(learned_ranks, total_count, user.daily_new_limit)


def _reviewed_today_ids(db: Session, user: User, today) -> set[int]:
    """오늘 이미 평가한 단어(오늘 새로 배운 단어 포함). 같은 날 세션을 이어서 해도 같은 복습 카드가 또 나오지 않게 뺀다."""
    return set(db.scalars(
        select(ReviewLog.word_id).distinct().where(ReviewLog.user_id == user.id, ReviewLog.study_date == today)
    ))


def _previous_study_day_word_ids(db: Session, user: User, today_start: datetime) -> list[int]:
    """"전날 외운 단어": 오늘 이전에 새 단어를 배운 가장 최근 날(어제 안 했으면 마지막 학습일)에 처음 배운 단어들."""
    last = db.scalar(
        select(func.max(UserWord.first_learned_at))
        .where(UserWord.user_id == user.id, UserWord.first_learned_at < today_start)
    )
    if last is None:
        return []
    day_start = datetime.combine(to_kst(last).date(), time.min, tzinfo=KST)
    return list(db.scalars(
        select(UserWord.word_id)
        .where(UserWord.user_id == user.id, UserWord.first_learned_at >= day_start,
               UserWord.first_learned_at < day_start + timedelta(days=1))
        .order_by(UserWord.word_id)
    ))


def _frequently_wrong_word_ids(db: Session, user: User) -> list[int]:
    """"자주 틀린 단어": 끝난 시험에서 틀린 횟수 + 복습 퀴즈에서 틀리거나 정답 확인을 쓴 횟수가 많은 순. 배운 단어만."""
    counts: dict[int, int] = {}
    exam_rows = db.execute(
        select(ExamItem.word_ref_id, func.count()).join(Exam, Exam.id == ExamItem.exam_id)
        .where(ExamItem.user_id == user.id, ExamItem.source == "word", ExamItem.is_correct.is_(False), Exam.status == "done")
        .group_by(ExamItem.word_ref_id)
    ).all()
    quiz_rows = db.execute(
        select(ReviewLog.word_id, func.count())
        .where(ReviewLog.user_id == user.id, ReviewLog.activity_type == "quiz", ReviewLog.result.in_(("wrong", "revealed")))
        .group_by(ReviewLog.word_id)
    ).all()
    for word_id, count in [*exam_rows, *quiz_rows]:
        counts[word_id] = counts.get(word_id, 0) + count
    if not counts:
        return []
    ranked = db.execute(
        select(Word.id, Word.frequency_rank).join(UserWord, UserWord.word_id == Word.id)
        .where(UserWord.user_id == user.id, Word.id.in_(counts))
    ).all()
    ranked.sort(key=lambda row: (-counts[row[0]], row[1]))  # 많이 틀린 순, 같으면 더 자주 쓰이는(순위 낮은) 단어 먼저
    return [word_id for word_id, _ in ranked[:REVIEW_CANDIDATE_LIMIT]]


def _card(word: Word, kind: str, per_day: int) -> SessionCard:
    return SessionCard(
        word_id=word.id, headword=word.headword, part_of_speech=word.part_of_speech, meaning_ko=word.meaning_ko,
        example_en=word.example_en, example_ko=word.example_ko, frequency_rank=word.frequency_rank, kind=kind,
        day_number=day_of_position(word.frequency_rank, per_day),
    )


def get_session(db: Session, user: User, rng: Random | None = None) -> SessionResponse:
    """오늘의 암기 세션: 오늘 배울 새 단어(기존 규칙)에 복습 단어(전날 단어 + 자주 틀린 단어)를 섞는다(FR-013)."""
    rng = rng or Random()
    today = to_kst(now_utc()).date()
    today_start = datetime.combine(today, time.min, tzinfo=KST)
    per_day = user.daily_new_limit

    new_items = study_service.get_new_words(db, user, study_service.MAX_NEW_WORDS_PER_REQUEST)
    new_cards = [
        SessionCard(**item.model_dump(), kind="new", day_number=day_of_position(item.frequency_rank, per_day))
        for item in new_items
    ]

    reviewed_today = _reviewed_today_ids(db, user, today)
    recent_ids = [i for i in _previous_study_day_word_ids(db, user, today_start) if i not in reviewed_today]
    wrong_ids = [i for i in _frequently_wrong_word_ids(db, user) if i not in reviewed_today]
    per_session = min(per_day, study_service.MAX_NEW_WORDS_PER_REQUEST)  # 한 세션의 새 단어는 최대 10개라서 복습 개수도 그에 맞춘다
    slots = review_slots(per_session, user.review_ratio_percent / 100, len(set(recent_ids) | set(wrong_ids)))
    chosen_ids = mix_review_words(recent_ids, wrong_ids, slots, rng)

    recent_set = set(recent_ids)
    words = {word.id: word for word in db.scalars(select(Word).where(Word.id.in_(chosen_ids)))}
    review_cards = [
        _card(words[word_id], "review_recent" if word_id in recent_set else "review_wrong", per_day)
        for word_id in chosen_ids
    ]

    summary = get_day_summary(db, user)
    return SessionResponse(
        today=today, current_day=summary.current_day, total_days=summary.total_days, learned_count=summary.learned_count,
        total_count=summary.total_count, finished=summary.finished, daily_new_limit=per_day,
        new_count=len(new_cards), review_count=len(review_cards), cards=interleave(new_cards, review_cards, rng),
    )


def review_word(db: Session, user: User, word_id: int, rating: str) -> FlashcardResponse:
    """복습 카드 평가: SM-2 복습 일정을 갱신하고 암기 이력(일차 포함)을 남긴다. 아직 배우지 않은 단어는 복습할 수 없다."""
    word = db.get(Word, word_id)
    if word is None:
        raise AppError(404, "WORD_NOT_FOUND", "존재하지 않는 단어입니다.")
    state_row = db.get(UserWord, (user.id, word_id))
    if state_row is None:
        raise AppError(409, "WORD_NOT_LEARNED", "아직 학습하지 않은 단어는 복습할 수 없습니다.")
    now = now_utc()
    today = to_kst(now).date()
    quality = flashcard_quality(rating)
    new_state = calculate_next(Sm2State(state_row.repetitions, state_row.interval_days, state_row.ease_factor), quality)
    state_row.repetitions, state_row.interval_days, state_row.ease_factor = (
        new_state.repetitions, new_state.interval_days, new_state.ease_factor,
    )
    state_row.next_review_date = today + timedelta(days=new_state.interval_days)
    state_row.last_reviewed_at = now
    db.add(ReviewLog(
        user_id=user.id, word_id=word_id, activity_type="flashcard", result=rating, max_hint_level=0, sm2_quality=quality,
        reviewed_at=now, study_date=today, day_number=day_of_position(word.frequency_rank, user.daily_new_limit),
    ))
    db.commit()  # 일정 갱신과 이력 추가가 함께 저장된다
    logger.info("복습 카드 평가 user_id=%s word_id=%s rating=%s", user.id, word_id, rating)
    return FlashcardResponse(
        word_id=word_id, sm2_quality=quality, interval_days=new_state.interval_days,
        next_review_date=state_row.next_review_date,
    )
