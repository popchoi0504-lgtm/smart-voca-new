# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 내 단어의 N일차 진도·오늘의 암기 세션·암기 이력 기록 테스트 (이슈 #27, VOCA-FR-011·013·014·031)
# 파일 위치: src/backend/tests/test_my_word_day.py
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from consent_helpers import SIGNUP_CONSENT
from app.core.timeutil import now_utc, today_kst
from app.models.my_word import MyWord
from app.models.my_word_review_log import MyWordReviewLog
from app.models.user import User

CREDENTIALS = {"email": "student@gmail.com", "password": "abcd1234"}
OTHER_CREDENTIALS = {"email": "other@gmail.com", "password": "abcd1234"}
WORD_COUNT = 25


@pytest.fixture
def client(api_client):
    assert api_client.post("/api/auth/signup", json={**CREDENTIALS, **SIGNUP_CONSENT}).status_code == 201
    for number in range(1, WORD_COUNT + 1):  # 등록 순서 = 순서(1~25)
        assert api_client.post("/api/my-words", json={"headword": f"my{number:02d}", "meaning_ko": f"뜻{number}"}).status_code == 201
    return api_client


def word_id(db_session, number, email=CREDENTIALS["email"]):
    user_id = db_session.scalar(select(User.id).where(User.email == email))
    return db_session.scalar(select(MyWord.id).where(MyWord.user_id == user_id, MyWord.headword == f"my{number:02d}"))


def backdate_learned(db_session, numbers, days_ago):
    """내 단어를 days_ago 일 전에 처음 배운 것으로 DB 에 직접 만든다(이력 + 배운 표시)."""
    user = db_session.scalar(select(User).where(User.email == CREDENTIALS["email"]))
    moment = now_utc() - timedelta(days=days_ago)
    for number in numbers:
        word = db_session.get(MyWord, word_id(db_session, number))
        word.repetitions, word.interval_days, word.last_reviewed_at = 1, 1, moment
        db_session.add(MyWordReviewLog(
            user_id=user.id, my_word_id=word.id, headword=word.headword, result="know", day_number=1, sm2_quality=5,
            reviewed_at=moment, study_date=today_kst() - timedelta(days=days_ago),
        ))
    db_session.commit()


def add_dont_know(db_session, number, times, days_ago=3):
    user = db_session.scalar(select(User).where(User.email == CREDENTIALS["email"]))
    word = db_session.get(MyWord, word_id(db_session, number))
    for _ in range(times):
        db_session.add(MyWordReviewLog(
            user_id=user.id, my_word_id=word.id, headword=word.headword, result="dont_know", day_number=1, sm2_quality=1,
            study_date=today_kst() - timedelta(days=days_ago),
        ))
    db_session.commit()


def session(client):
    response = client.get("/api/my-words/session")
    assert response.status_code == 200
    return response.json()


def numbers(cards):
    return [int(card["headword"][2:]) for card in cards]


# ---------- 로그인 ----------

def test_session_and_progress_need_login(api_client):
    assert api_client.get("/api/my-words/session").status_code == 401
    assert api_client.get("/api/my-words/progress").status_code == 401


# ---------- 진도 ----------

def test_progress_for_fresh_words_and_for_no_words(client, api_client):
    assert client.get("/api/my-words/progress").json() == {
        "current_day": 1, "total_days": 3, "learned_count": 0, "total_count": 25, "finished": False}
    api_client.post("/api/auth/logout")
    api_client.post("/api/auth/signup", json={**OTHER_CREDENTIALS, **SIGNUP_CONSENT})  # 단어 없는 회원
    assert api_client.get("/api/my-words/progress").json() == {
        "current_day": None, "total_days": 0, "learned_count": 0, "total_count": 0, "finished": False}


def test_progress_moves_with_learning_and_limit(client, db_session):
    backdate_learned(db_session, range(1, 11), days_ago=1)
    assert client.get("/api/my-words/progress").json()["current_day"] == 2
    client.patch("/api/me/settings", json={"daily_new_limit": 20})
    assert client.get("/api/my-words/progress").json() == {
        "current_day": 1, "total_days": 2, "learned_count": 10, "total_count": 25, "finished": False}


def test_progress_finished_when_all_learned(client, db_session):
    backdate_learned(db_session, range(1, WORD_COUNT + 1), days_ago=2)
    body = client.get("/api/my-words/progress").json()
    assert body["finished"] is True and body["current_day"] is None
    assert session(client)["new_count"] == 0


# ---------- 세션: 새 단어 ----------

def test_fresh_session_has_new_cards_in_registration_order(client):
    body = session(client)
    assert (body["current_day"], body["total_days"], body["new_count"], body["review_count"]) == (1, 3, 10, 0)
    assert numbers(body["cards"]) == list(range(1, 11)) and {c["kind"] for c in body["cards"]} == {"new"}
    assert set(body["cards"][0]) == {"my_word_id", "headword", "meaning_ko", "kind", "day_number"}
    assert {c["day_number"] for c in body["cards"]} == {1}


def test_new_card_day_numbers_follow_limit(client):
    client.patch("/api/me/settings", json={"daily_new_limit": 5})
    body = session(client)
    assert numbers(body["cards"]) == [1, 2, 3, 4, 5] and body["total_days"] == 5


def test_session_skips_words_already_learned(client, db_session):
    backdate_learned(db_session, range(1, 4), days_ago=1)
    new_cards = [c for c in session(client)["cards"] if c["kind"] == "new"]
    assert numbers(new_cards) == list(range(4, 14))
    assert new_cards[0]["day_number"] == 1 and new_cards[-1]["day_number"] == 2


# ---------- 세션: 복습 섞기 ----------

def test_previous_day_words_are_mixed_in(client, db_session):
    backdate_learned(db_session, range(1, 11), days_ago=1)
    body = session(client)
    assert (body["new_count"], body["review_count"]) == (10, 3)
    review = [c for c in body["cards"] if c["kind"] != "new"]
    assert {c["kind"] for c in review} == {"review_recent"} and set(numbers(review)) <= set(range(1, 11))
    assert numbers([c for c in body["cards"] if c["kind"] == "new"]) == list(range(11, 21))


def test_frequently_unknown_words_are_mixed_in(client, db_session):
    backdate_learned(db_session, [3, 4], days_ago=10)
    backdate_learned(db_session, range(11, 21), days_ago=5)
    add_dont_know(db_session, 3, times=3)
    add_dont_know(db_session, 4, times=1)
    review = [c for c in session(client)["cards"] if c["kind"] != "new"]
    assert sorted(c["kind"] for c in review) == ["review_recent", "review_recent", "review_wrong"]
    assert numbers([c for c in review if c["kind"] == "review_wrong"]) == [3]


def test_words_reviewed_today_are_not_offered_again(client, db_session):
    backdate_learned(db_session, range(1, 11), days_ago=1)
    first = [c for c in session(client)["cards"] if c["kind"] != "new"]
    for card in first:
        assert client.post(f"/api/my-words/{card['my_word_id']}/review", json={"rating": "know"}).status_code == 200
    second = [c for c in session(client)["cards"] if c["kind"] != "new"]
    assert {c["my_word_id"] for c in first}.isdisjoint({c["my_word_id"] for c in second})


def test_new_words_learned_today_count_toward_daily_target(client):
    first = session(client)["cards"][:4]
    for card in first:
        client.post(f"/api/my-words/{card['my_word_id']}/review", json={"rating": "know"})
    after = session(client)
    assert numbers(after["cards"]) == list(range(5, 11)) and after["learned_count"] == 4 and after["review_count"] == 0


def test_deleted_words_do_not_come_back_as_review(client, db_session):
    backdate_learned(db_session, range(1, 11), days_ago=1)
    for number in range(1, 11):
        assert client.delete(f"/api/my-words/{word_id(db_session, number)}").status_code == 204
    body = session(client)
    assert body["review_count"] == 0 and body["total_count"] == 15


def test_review_uses_only_my_own_history(client, db_session, api_client):
    backdate_learned(db_session, range(1, 11), days_ago=1)
    api_client.post("/api/auth/logout")
    api_client.post("/api/auth/signup", json={**OTHER_CREDENTIALS, **SIGNUP_CONSENT})
    api_client.post("/api/my-words", json={"headword": "mine", "meaning_ko": "내 것"})
    body = session(api_client)
    assert body["review_count"] == 0 and [c["headword"] for c in body["cards"]] == ["mine"]


# ---------- 암기 이력 기록 (FR-014) ----------

def test_review_logs_who_when_which_word_and_day(client, db_session):
    target = word_id(db_session, 12)  # 12번째 단어 → 하루 10개 기준 2일차
    assert client.post(f"/api/my-words/{target}/review", json={"rating": "unsure"}).status_code == 200
    user = db_session.scalar(select(User))
    log = db_session.scalar(select(MyWordReviewLog))
    assert (log.user_id, log.my_word_id, log.headword, log.result, log.day_number, log.study_date) == (
        user.id, target, "my12", "unsure", 2, today_kst())
    assert log.sm2_quality == 3 and log.reviewed_at is not None


def test_each_review_adds_one_log_and_failed_review_adds_none(client, db_session):
    target = word_id(db_session, 1)
    for rating in ("dont_know", "know"):
        assert client.post(f"/api/my-words/{target}/review", json={"rating": rating}).status_code == 200
    assert client.post("/api/my-words/999999/review", json={"rating": "know"}).status_code == 404
    assert client.post(f"/api/my-words/{target}/review", json={"rating": "perfect"}).status_code == 422
    assert db_session.scalar(select(func.count()).select_from(MyWordReviewLog)) == 2


def test_log_survives_deleting_the_word(client, db_session):
    target = word_id(db_session, 2)
    client.post(f"/api/my-words/{target}/review", json={"rating": "know"})
    assert client.delete(f"/api/my-words/{target}").status_code == 204
    log = db_session.scalar(select(MyWordReviewLog))
    assert log.headword == "my02" and log.my_word_id == target


def test_cannot_review_other_members_word(client, db_session, api_client):
    target = word_id(db_session, 1)
    api_client.post("/api/auth/logout")
    api_client.post("/api/auth/signup", json={**OTHER_CREDENTIALS, **SIGNUP_CONSENT})
    assert api_client.post(f"/api/my-words/{target}/review", json={"rating": "know"}).status_code == 404
    assert db_session.scalar(select(func.count()).select_from(MyWordReviewLog)) == 0


def test_existing_study_endpoint_still_works(client):
    body = client.get("/api/my-words/study").json()
    assert body["due_total"] == WORD_COUNT and len(body["items"]) == 20


# ---------- 복습 비율 설정 (이슈 #28, VOCA-FR-061) ----------

@pytest.mark.parametrize("percent,expected_reviews", [(0, 0), (10, 1), (30, 3), (50, 5)])
def test_review_ratio_setting_changes_my_word_review_count(client, db_session, percent, expected_reviews):
    backdate_learned(db_session, range(1, 11), days_ago=1)
    assert client.patch("/api/me/settings", json={"review_ratio_percent": percent}).status_code == 200
    body = session(client)
    assert body["review_count"] == expected_reviews and body["new_count"] == 10


def test_my_word_review_ratio_zero_gives_only_new_cards(client, db_session):
    backdate_learned(db_session, range(1, 11), days_ago=1)
    client.patch("/api/me/settings", json={"review_ratio_percent": 0})
    assert {c["kind"] for c in session(client)["cards"]} == {"new"}
