# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 암기 이력의 일차 기록(review_logs.day_number)과 내 단어 이력 표 테스트 (N일차 진도 설계서 4장, 이슈 #27, VOCA-FR-014)
# 파일 위치: src/backend/tests/test_day_log.py
import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from consent_helpers import SIGNUP_CONSENT
from app.core.timeutil import now_utc, today_kst
from app.models.my_word_review_log import MyWordReviewLog
from app.models.review_log import ReviewLog
from app.models.user import User
from app.models.word import Word

CREDENTIALS = {"email": "student@gmail.com", "password": "abcd1234"}
PASSWORD = "abcd1234"


@pytest.fixture
def words(db_session):
    """순위 1~30 의 가짜 단어 30개."""
    db_session.add_all(
        Word(headword=f"word{rank:02d}", part_of_speech="n.", meaning_ko=f"뜻{rank}", example_en=f"I see word{rank:02d}.",
             example_ko="예문", frequency_rank=rank)
        for rank in range(1, 31)
    )
    db_session.commit()


@pytest.fixture
def client(api_client, words):
    assert api_client.post("/api/auth/signup", json={**CREDENTIALS, **SIGNUP_CONSENT}).status_code == 201
    return api_client


def learn(client, db_session, rank):
    """순위가 rank 인 단어를 새 단어로 평가해 기록을 만든다."""
    word_id = db_session.scalar(select(Word.id).where(Word.frequency_rank == rank))
    response = client.post("/api/study/flashcard", json={"word_id": word_id, "rating": "know"})
    assert response.status_code == 200
    return word_id


def day_of_log(db_session, word_id):
    db_session.expire_all()
    return db_session.scalar(select(ReviewLog.day_number).where(ReviewLog.word_id == word_id))


# ---------- 새 단어 평가 때 일차 기록 (FR-014) ----------

@pytest.mark.parametrize("rank,expected_day", [(1, 1), (10, 1), (11, 2), (20, 2), (21, 3), (30, 3)])
def test_flashcard_log_stores_day_of_the_word(client, db_session, rank, expected_day):
    """기본 하루 학습량은 10개: 1~10위는 1일차, 11~20위는 2일차, 21~30위는 3일차."""
    assert day_of_log(db_session, learn(client, db_session, rank)) == expected_day


def test_log_day_follows_daily_limit_at_that_moment(client, db_session):
    first = learn(client, db_session, 11)  # 학습량 10 → 2일차
    assert client.patch("/api/me/settings", json={"daily_new_limit": 20}).status_code == 200
    second = learn(client, db_session, 12)  # 학습량 20 → 1일차
    assert day_of_log(db_session, first) == 2  # 이미 적힌 기록은 바뀌지 않는다
    assert day_of_log(db_session, second) == 1


def test_log_keeps_who_when_which_word_and_day(client, db_session):
    """FR-014 의 네 가지: 누가(user_id)·언제(reviewed_at, study_date)·어느 단어(word_id)·몇 일차(day_number)."""
    word_id = learn(client, db_session, 15)
    log = db_session.scalar(select(ReviewLog).where(ReviewLog.word_id == word_id))
    user = db_session.scalar(select(User))
    assert (log.user_id, log.word_id, log.day_number, log.study_date) == (user.id, word_id, 2, today_kst())
    assert log.reviewed_at is not None


def test_day_number_check_constraint(db_session):
    user = User(email="x@gmail.com", password_hash="x")
    db_session.add(user)
    db_session.flush()
    word = Word(headword="w", part_of_speech="n.", meaning_ko="뜻", example_en="w", example_ko="x", frequency_rank=1)
    db_session.add(word)
    db_session.commit()

    def log(day):
        return ReviewLog(user_id=user.id, word_id=word.id, activity_type="flashcard", result="know", sm2_quality=5,
                         study_date=today_kst(), day_number=day)

    db_session.add(log(None))  # 옛 기록·퀴즈 기록처럼 일차가 없는 행은 허용
    db_session.commit()
    db_session.add(log(0))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


# ---------- 내 단어 이력 표 (FR-014, 내 단어) ----------

def make_my_log(user_id, **override):
    values = dict(user_id=user_id, my_word_id=5, headword="apple", result="know", day_number=1, sm2_quality=5, study_date=today_kst())
    values.update(override)
    return MyWordReviewLog(**values)


def test_my_word_review_log_defaults_and_fields(db_session):
    user = User(email="x@gmail.com", password_hash="x")
    db_session.add(user)
    db_session.commit()
    db_session.add(make_my_log(user.id, my_word_id=999))  # 존재하지 않는 내 단어 번호여도 저장된다(FK 없음)
    db_session.commit()
    log = db_session.scalar(select(MyWordReviewLog))
    assert (log.headword, log.result, log.day_number, log.my_word_id) == ("apple", "know", 1, 999) and log.reviewed_at is not None


@pytest.mark.parametrize("override", [{"result": "correct"}, {"day_number": 0}, {"sm2_quality": 6}, {"sm2_quality": -1}])
def test_my_word_review_log_rejects_bad_values(db_session, override):
    user = User(email="x@gmail.com", password_hash="x")
    db_session.add(user)
    db_session.commit()
    db_session.add(make_my_log(user.id, **override))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


# ---------- 탈퇴 ----------

def test_withdraw_deletes_my_word_review_logs_of_that_user_only(client, db_session):
    leaver = db_session.scalar(select(User).where(User.email == CREDENTIALS["email"]))
    stayer = User(email="stay@gmail.com", password_hash="x")
    db_session.add(stayer)
    db_session.commit()
    db_session.add_all([make_my_log(leaver.id), make_my_log(stayer.id)])
    db_session.commit()
    response = client.post("/api/me/withdraw", json={"password": PASSWORD, "confirm_text": "탈퇴합니다"})
    assert response.status_code == 204
    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(MyWordReviewLog)) == 1
    assert db_session.scalar(select(MyWordReviewLog.user_id)) == stayer.id
