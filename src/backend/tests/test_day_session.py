# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 오늘의 암기 세션(새 단어 + 복습 섞기)·복습 카드 평가·진도 요약의 일차 테스트 (이슈 #27, VOCA-FR-011·013·014·031)
# 파일 위치: src/backend/tests/test_day_session.py
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from consent_helpers import SIGNUP_CONSENT
from app.core.timeutil import now_utc, to_kst, today_kst
from app.models.exam import Exam, ExamItem
from app.models.review_log import ReviewLog
from app.models.user import User
from app.models.user_word import UserWord
from app.models.word import Word

CREDENTIALS = {"email": "student@gmail.com", "password": "abcd1234"}
OTHER_CREDENTIALS = {"email": "other@gmail.com", "password": "abcd1234"}
WORD_COUNT = 40


@pytest.fixture
def words(db_session):
    """순위 1~40 의 가짜 단어 40개."""
    db_session.add_all(
        Word(headword=f"word{rank:02d}", part_of_speech="n.", meaning_ko=f"뜻{rank}", example_en=f"I see word{rank:02d}.",
             example_ko="예문", frequency_rank=rank)
        for rank in range(1, WORD_COUNT + 1)
    )
    db_session.commit()


@pytest.fixture
def client(api_client, words):
    assert api_client.post("/api/auth/signup", json={**CREDENTIALS, **SIGNUP_CONSENT}).status_code == 201
    return api_client


def me(db_session, email=CREDENTIALS["email"]) -> User:
    return db_session.scalar(select(User).where(User.email == email))


def word_id(db_session, rank) -> int:
    return db_session.scalar(select(Word.id).where(Word.frequency_rank == rank))


def mark_learned(db_session, user, ranks, days_ago):
    """단어를 days_ago 일 전에 처음 배운 것으로 DB 에 직접 만든다."""
    moment = now_utc() - timedelta(days=days_ago)
    for rank in ranks:
        db_session.add(UserWord(
            user_id=user.id, word_id=word_id(db_session, rank), repetitions=1, interval_days=1, ease_factor=Decimal("2.50"),
            next_review_date=today_kst(), first_learned_at=moment, last_reviewed_at=moment,
        ))
    db_session.commit()


def add_quiz_wrong(db_session, user, rank, times):
    for _ in range(times):
        db_session.add(ReviewLog(
            user_id=user.id, word_id=word_id(db_session, rank), activity_type="quiz", result="wrong", sm2_quality=1,
            study_date=today_kst() - timedelta(days=3),
        ))
    db_session.commit()


def add_exam_wrong(db_session, user, rank, times):
    for _ in range(times):
        exam = Exam(user_id=user.id, question_count=1, direction="mixed", format="mixed", scope="all", status="done",
                    correct_count=0, score=0, created_at=now_utc(), finished_at=now_utc(), exam_date=today_kst())
        db_session.add(exam)
        db_session.flush()
        db_session.add(ExamItem(
            exam_id=exam.id, user_id=user.id, position=1, source="word", word_ref_id=word_id(db_session, rank),
            headword=f"word{rank:02d}", meaning_ko="뜻", direction="en_to_ko", format="short", correct_answer="뜻",
            is_correct=False, answered_at=now_utc(),
        ))
    db_session.commit()


def session(client):
    response = client.get("/api/study/session")
    assert response.status_code == 200
    return response.json()


def ranks(cards):
    return [card["frequency_rank"] for card in cards]


# ---------- 로그인 ----------

def test_session_and_review_need_login(api_client):
    assert api_client.get("/api/study/session").status_code == 401
    assert api_client.post("/api/study/review", json={"word_id": 1, "rating": "know"}).status_code == 401


# ---------- 세션: 새 단어 ----------

def test_new_user_session_has_only_new_cards_of_day_one(client):
    body = session(client)
    assert (body["current_day"], body["total_days"], body["learned_count"], body["total_count"], body["finished"]) == (1, 4, 0, 40, False)
    assert (body["new_count"], body["review_count"], body["daily_new_limit"]) == (10, 0, 10)
    assert {card["kind"] for card in body["cards"]} == {"new"}
    assert ranks(body["cards"]) == list(range(1, 11)) and {card["day_number"] for card in body["cards"]} == {1}


def test_card_contains_study_fields(client):
    card = session(client)["cards"][0]
    assert set(card) == {"word_id", "headword", "part_of_speech", "meaning_ko", "example_en", "example_ko",
                         "frequency_rank", "kind", "day_number"}


def test_card_day_numbers_follow_daily_limit(client):
    assert client.patch("/api/me/settings", json={"daily_new_limit": 5}).status_code == 200
    body = session(client)
    assert body["total_days"] == 8 and body["daily_new_limit"] == 5
    assert [card["day_number"] for card in body["cards"]] == [1, 1, 1, 1, 1]  # 하루 5개 → 새 단어 5개, 모두 1일차


# ---------- 세션: 복습 섞기 (FR-013) ----------

def test_previous_day_words_are_mixed_in_as_review_cards(client, db_session):
    mark_learned(db_session, me(db_session), range(1, 11), days_ago=1)  # 어제 1~10위를 배움
    body = session(client)
    assert (body["new_count"], body["review_count"]) == (10, 3)  # 하루 학습량 10 의 30% = 3
    review = [card for card in body["cards"] if card["kind"] != "new"]
    assert {card["kind"] for card in review} == {"review_recent"} and set(ranks(review)) <= set(range(1, 11))
    new = [card for card in body["cards"] if card["kind"] == "new"]
    assert ranks(new) == list(range(11, 21))  # 새 단어는 아직 안 배운 11~20위, 학습 순서 그대로
    assert body["current_day"] == 2 and body["learned_count"] == 10


def test_frequently_wrong_words_are_mixed_in(client, db_session):
    user = me(db_session)
    mark_learned(db_session, user, [5, 7], days_ago=10)  # 오래전에 배운 두 단어
    mark_learned(db_session, user, range(11, 21), days_ago=5)  # "전날"(마지막 학습일)에 배운 단어들
    add_quiz_wrong(db_session, user, 5, times=3)  # 5위: 퀴즈에서 3번 틀림
    add_exam_wrong(db_session, user, 7, times=1)  # 7위: 시험에서 1번 틀림
    review = [card for card in session(client)["cards"] if card["kind"] != "new"]
    assert len(review) == 3
    assert sorted(card["kind"] for card in review) == ["review_recent", "review_recent", "review_wrong"]
    assert [card["frequency_rank"] for card in review if card["kind"] == "review_wrong"] == [5]  # 가장 많이 틀린 단어
    assert all(11 <= card["frequency_rank"] <= 20 for card in review if card["kind"] == "review_recent")


def test_wrong_count_adds_exam_and_quiz(client, db_session):
    user = me(db_session)
    mark_learned(db_session, user, [5, 7, 9], days_ago=10)
    add_quiz_wrong(db_session, user, 5, times=1)
    add_exam_wrong(db_session, user, 7, times=2)
    add_quiz_wrong(db_session, user, 9, times=1)
    add_exam_wrong(db_session, user, 9, times=1)  # 9위: 퀴즈 1 + 시험 1 = 2 (7위와 동률, 순위가 낮은 7위가 먼저)
    assert client.patch("/api/me/settings", json={"daily_new_limit": 20}).status_code == 200  # 슬롯 6 → 반반 = 전날 3, 틀림 3
    review = [card for card in session(client)["cards"] if card["kind"] != "new"]
    assert sorted(ranks(review)) == [5, 7, 9]  # 전날(10일 전) 단어 3개는 recent 후보이기도 하지만 틀린 단어 후보와 같은 단어
    assert len(review) == 3


def test_unfinished_exam_wrong_answers_do_not_count(client, db_session):
    user = me(db_session)
    mark_learned(db_session, user, [5], days_ago=10)
    exam = Exam(user_id=user.id, question_count=1, direction="mixed", format="mixed", scope="all", status="in_progress",
                created_at=now_utc())
    db_session.add(exam)
    db_session.flush()
    db_session.add(ExamItem(exam_id=exam.id, user_id=user.id, position=1, source="word", word_ref_id=word_id(db_session, 5),
                            headword="word05", meaning_ko="뜻", direction="en_to_ko", format="short", correct_answer="뜻", is_correct=False))
    db_session.commit()
    from app.services import day_session_service
    assert day_session_service._frequently_wrong_word_ids(db_session, user) == []


def test_words_reviewed_today_are_not_offered_again(client, db_session):
    mark_learned(db_session, me(db_session), range(1, 11), days_ago=1)
    first = [card for card in session(client)["cards"] if card["kind"] != "new"]
    for card in first:
        assert client.post("/api/study/review", json={"word_id": card["word_id"], "rating": "know"}).status_code == 200
    second = [card for card in session(client)["cards"] if card["kind"] != "new"]
    assert {c["word_id"] for c in first}.isdisjoint({c["word_id"] for c in second})
    assert len(second) == 3


def test_words_learned_today_are_not_review_cards(client, db_session):
    first = session(client)["cards"]
    for card in first[:3]:
        client.post("/api/study/flashcard", json={"word_id": card["word_id"], "rating": "know"})
    after = session(client)
    assert after["review_count"] == 0  # 오늘 배운 단어는 복습이 아니다(전날 단어도 없음)
    assert ranks(after["cards"]) == list(range(4, 11)) and after["learned_count"] == 3


def test_review_cards_use_only_my_own_history(client, db_session, api_client):
    mark_learned(db_session, me(db_session), range(1, 11), days_ago=1)
    api_client.post("/api/auth/logout")
    api_client.post("/api/auth/signup", json={**OTHER_CREDENTIALS, **SIGNUP_CONSENT})
    body = session(api_client)
    assert body["review_count"] == 0 and body["learned_count"] == 0 and ranks(body["cards"]) == list(range(1, 11))


def test_review_only_session_when_nothing_new_is_left_today(client, db_session):
    user = me(db_session)
    mark_learned(db_session, user, range(1, 11), days_ago=1)
    for card in [c for c in session(client)["cards"] if c["kind"] == "new"]:
        client.post("/api/study/flashcard", json={"word_id": card["word_id"], "rating": "know"})  # 오늘 목표 10개 완료
    body = session(client)
    assert body["new_count"] == 0 and all(card["kind"] != "new" for card in body["cards"])


# ---------- 복습 카드 평가 (FR-014) ----------

def test_review_updates_schedule_and_logs_day(client, db_session):
    user = me(db_session)
    mark_learned(db_session, user, [12], days_ago=1)
    target = word_id(db_session, 12)
    response = client.post("/api/study/review", json={"word_id": target, "rating": "know"})
    assert response.status_code == 200
    body = response.json()
    assert body["word_id"] == target and body["interval_days"] >= 1 and body["sm2_quality"] >= 3
    db_session.expire_all()
    row = db_session.get(UserWord, (user.id, target))
    assert row.next_review_date == today_kst() + timedelta(days=row.interval_days)
    log = db_session.scalar(select(ReviewLog).where(ReviewLog.word_id == target))
    # 누가·언제·어느 단어·몇 일차: 12위는 하루 10개 기준 2일차
    assert (log.user_id, log.activity_type, log.result, log.day_number, log.study_date) == (user.id, "flashcard", "know", 2, today_kst())


def test_review_does_not_change_first_learned_date(client, db_session):
    user = me(db_session)
    mark_learned(db_session, user, [3], days_ago=4)
    target = word_id(db_session, 3)
    before = db_session.get(UserWord, (user.id, target)).first_learned_at
    client.post("/api/study/review", json={"word_id": target, "rating": "unsure"})
    db_session.expire_all()
    assert db_session.get(UserWord, (user.id, target)).first_learned_at == before


def test_review_of_unlearned_word_is_409_and_unknown_is_404(client, db_session):
    response = client.post("/api/study/review", json={"word_id": word_id(db_session, 1), "rating": "know"})
    assert response.status_code == 409 and response.json()["error"]["code"] == "WORD_NOT_LEARNED"
    assert client.post("/api/study/review", json={"word_id": 99999, "rating": "know"}).status_code == 404
    assert db_session.scalar(select(func.count()).select_from(ReviewLog)) == 0


@pytest.mark.parametrize("body", [{"word_id": 1, "rating": "perfect"}, {"word_id": 0, "rating": "know"}, {"rating": "know"}])
def test_review_rejects_bad_input(client, body):
    assert client.post("/api/study/review", json=body).status_code == 422


def test_other_member_cannot_review_my_learned_word(client, db_session, api_client):
    mark_learned(db_session, me(db_session), [1], days_ago=1)
    target = word_id(db_session, 1)
    api_client.post("/api/auth/logout")
    api_client.post("/api/auth/signup", json={**OTHER_CREDENTIALS, **SIGNUP_CONSENT})
    assert api_client.post("/api/study/review", json={"word_id": target, "rating": "know"}).status_code == 409


# ---------- 진도 요약의 현재 일차 (FR-031) ----------

def summary_day(client):
    return client.get("/api/progress/summary").json()["day"]


def test_summary_day_moves_with_progress(client, db_session):
    user = me(db_session)
    assert summary_day(client) == {"current_day": 1, "total_days": 4, "finished": False}
    mark_learned(db_session, user, range(1, 6), days_ago=1)
    assert summary_day(client)["current_day"] == 1  # 1일차를 반만 배움
    mark_learned(db_session, user, range(6, 11), days_ago=1)
    assert summary_day(client)["current_day"] == 2


def test_summary_day_follows_daily_limit_change(client, db_session):
    mark_learned(db_session, me(db_session), range(1, 11), days_ago=1)
    assert summary_day(client)["current_day"] == 2
    client.patch("/api/me/settings", json={"daily_new_limit": 20})
    assert summary_day(client) == {"current_day": 1, "total_days": 2, "finished": False}  # 11번은 아직 1일차에 속한다


def test_summary_day_finished_when_all_learned(client, db_session):
    mark_learned(db_session, me(db_session), range(1, WORD_COUNT + 1), days_ago=2)
    assert summary_day(client) == {"current_day": None, "total_days": 4, "finished": True}
    body = session(client)
    assert body["finished"] is True and body["current_day"] is None and body["new_count"] == 0


def test_session_total_follows_plan_limit(client, db_session, monkeypatch):
    """무료 요금제 범위(설정 free_word_limit)만큼만 진도에 센다."""
    monkeypatch.setattr("app.services.study_service.get_settings", lambda: type("S", (), {"free_word_limit": 20})())
    body = session(client)
    assert body["total_count"] == 20 and body["total_days"] == 2
    assert max(ranks(body["cards"])) <= 20


# ---------- 복습 비율 설정 (이슈 #28, VOCA-FR-061) ----------

def set_ratio(client, percent):
    assert client.patch("/api/me/settings", json={"review_ratio_percent": percent}).status_code == 200


@pytest.mark.parametrize("percent,expected_reviews", [(0, 0), (10, 1), (30, 3), (50, 5)])
def test_review_ratio_setting_changes_review_card_count(client, db_session, percent, expected_reviews):
    """하루 학습량 10 기준: 비율 × 10 개(반올림). 0 이면 복습을 섞지 않는다."""
    mark_learned(db_session, me(db_session), range(1, 11), days_ago=1)
    set_ratio(client, percent)
    body = session(client)
    assert body["review_count"] == expected_reviews and body["new_count"] == 10
    assert len([card for card in body["cards"] if card["kind"] != "new"]) == expected_reviews


def test_review_ratio_zero_still_gives_new_cards_in_order(client, db_session):
    mark_learned(db_session, me(db_session), range(1, 11), days_ago=1)
    set_ratio(client, 0)
    assert ranks(session(client)["cards"]) == list(range(11, 21))


def test_small_nonzero_ratio_gives_at_least_one_review_card(client, db_session):
    mark_learned(db_session, me(db_session), range(1, 11), days_ago=1)
    set_ratio(client, 1)  # 10 × 1% = 0.1 → 반올림하면 0 이지만 0 이 아니면 최소 1장
    assert session(client)["review_count"] == 1


def test_review_ratio_follows_daily_limit(client, db_session):
    mark_learned(db_session, me(db_session), range(1, 21), days_ago=1)
    client.patch("/api/me/settings", json={"daily_new_limit": 20, "review_ratio_percent": 50})
    assert session(client)["review_count"] == 5  # 한 세션의 새 단어는 최대 10개라서 10 × 50%
