# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 시험 API 통합 테스트 (시작·제출·채점·이력·권한, 이슈 #25, VOCA-FR-021~026)
# 파일 위치: src/backend/tests/test_exam.py
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from consent_helpers import SIGNUP_CONSENT
from app.core.timeutil import now_utc, today_kst
from app.models.exam import Exam, ExamItem
from app.models.my_word import MyWord
from app.models.review_log import ReviewLog
from app.models.user import User
from app.models.user_word import UserWord
from app.models.word import Word
from app.services import exam_service

CREDENTIALS = {"email": "student@gmail.com", "password": "abcd1234"}
OTHER_CREDENTIALS = {"email": "other@gmail.com", "password": "abcd1234"}
WORDS = [("apple", "사과"), ("pear", "배"), ("orange", "귤"), ("grape", "포도"), ("lemon", "레몬"), ("peach", "복숭아")]


@pytest.fixture
def client(api_client):
    assert api_client.post("/api/auth/signup", json={**CREDENTIALS, **SIGNUP_CONSENT}).status_code == 201
    return api_client


@pytest.fixture
def with_words(client):
    for headword, meaning in WORDS:
        assert client.post("/api/my-words", json={"headword": headword, "meaning_ko": meaning}).status_code == 201
    return client


def start(client, **body):
    return client.post("/api/exams", json=body)


def items_in_db(db_session, exam_id):
    db_session.expire_all()
    return db_session.scalars(select(ExamItem).where(ExamItem.exam_id == exam_id).order_by(ExamItem.position)).all()


def correct_answers(db_session, exam_id) -> list[dict]:
    """DB 에 저장된 정답으로 모두 맞히는 제출 본문을 만든다."""
    return [{"item_id": item.id, "answer": item.correct_answer} for item in items_in_db(db_session, exam_id)]


# ---------- 로그인 ----------

def test_exam_api_needs_login(api_client):
    assert api_client.post("/api/exams", json={}).status_code == 401
    assert api_client.get("/api/exams").status_code == 401
    assert api_client.post("/api/exams/1/submit", json={"answers": []}).status_code == 401
    assert api_client.get("/api/exams/1").status_code == 401


# ---------- 시작: 문제 수·방향·형식 (FR-021·023·024) ----------

def test_start_makes_requested_number_of_questions(with_words):
    body = start(with_words, question_count=4).json()
    assert body["question_count"] == 4 and len(body["items"]) == 4 and body["notice"] is None
    assert [q["position"] for q in body["items"]] == [1, 2, 3, 4]
    assert len({q["item_id"] for q in body["items"]}) == 4


def test_start_uses_defaults_when_body_is_empty(with_words):
    body = start(with_words).json()
    assert body["requested_count"] == 10 and body["question_count"] == 6  # 기본 10문제를 요청했지만 단어는 6개뿐
    assert body["notice"] == "단어가 6개뿐이라 6문제만 출제했어요."


@pytest.mark.parametrize("body", [
    {"question_count": 0}, {"question_count": 51}, {"question_count": "5"}, {"direction": "random"},
    {"format": "ox"}, {"scope": "everything"},
])
def test_start_rejects_bad_input(with_words, body):
    assert start(with_words, **body).status_code == 422


@pytest.mark.parametrize("direction", ["en_to_ko", "ko_to_en"])
def test_fixed_direction_applies_to_every_question(with_words, db_session, direction):
    body = start(with_words, question_count=6, direction=direction).json()
    assert {q["direction"] for q in body["items"]} == {direction}
    for question, item in zip(body["items"], items_in_db(db_session, body["exam_id"])):
        # 영→한이면 영단어를 보여 주고, 한→영이면 뜻을 보여 준다
        assert question["prompt"] == (item.headword if direction == "en_to_ko" else item.meaning_ko)


def test_mixed_direction_and_format_can_produce_both(with_words):
    directions, formats = set(), set()
    for _ in range(8):
        for question in start(with_words, question_count=6, direction="mixed", format="mixed").json()["items"]:
            directions.add(question["direction"])
            formats.add(question["format"])
    assert directions == {"en_to_ko", "ko_to_en"} and formats == {"short", "choice"}


def test_choice_questions_have_four_unique_options_with_the_answer(with_words, db_session):
    body = start(with_words, question_count=6, format="choice").json()
    for question, item in zip(body["items"], items_in_db(db_session, body["exam_id"])):
        assert question["format"] == "choice" and len(question["choices"]) == 4 and len(set(question["choices"])) == 4
        assert item.correct_answer in question["choices"]


def test_short_questions_have_no_choices(with_words):
    assert {q["choices"] for q in start(with_words, format="short").json()["items"]} == {None}


def test_start_response_never_contains_the_answer(with_words, db_session):
    """시험 시작 응답에 정답이 들어 있지 않다: 단답형은 정답 글자가 어디에도 없고, 보기는 문제 글자 외 정답 표시가 없다."""
    response = start(with_words, format="short", direction="ko_to_en", question_count=6)
    assert set(response.json()["items"][0]) == {"item_id", "position", "direction", "format", "prompt", "choices"}
    for item in items_in_db(db_session, response.json()["exam_id"]):
        assert f'"{item.correct_answer}"' not in response.text  # 영단어 정답이 문자열로 나가지 않는다


def test_choice_falls_back_to_short_when_options_cannot_be_made(client):
    client.post("/api/my-words", json={"headword": "solo", "meaning_ko": "혼자"})  # 단어 1개, 공용 단어도 없음
    body = start(client, format="choice", question_count=1).json()
    assert body["items"][0]["format"] == "short"


def test_choice_uses_shared_words_for_missing_options(client, db_session):
    client.post("/api/my-words", json={"headword": "solo", "meaning_ko": "혼자"})
    for rank, (headword, meaning) in enumerate(WORDS, start=1):
        db_session.add(Word(headword=headword, part_of_speech="n.", meaning_ko=meaning, example_en=f"I like {headword}.",
                            example_ko="예문", frequency_rank=rank))
    db_session.commit()
    question = start(client, format="choice", question_count=1, scope="my").json()["items"][0]
    assert question["format"] == "choice" and len(question["choices"]) == 4


# ---------- 시험 범위 ----------

def test_no_words_returns_422(client):
    response = start(client)
    assert response.status_code == 422 and response.json()["error"]["code"] == "EXAM_NO_WORDS"


def test_scope_my_uses_only_my_words(with_words, db_session):
    db_session.add(Word(headword="shared", part_of_speech="n.", meaning_ko="공용", example_en="shared", example_ko="x", frequency_rank=1))
    db_session.commit()
    exam_id = start(with_words, scope="my", question_count=50).json()["exam_id"]
    assert {item.source for item in items_in_db(db_session, exam_id)} == {"my_word"}


def test_scope_learned_uses_only_studied_shared_words(client, db_session):
    user = db_session.scalar(select(User))
    for rank, (headword, meaning) in enumerate(WORDS[:3], start=1):
        db_session.add(Word(headword=headword, part_of_speech="n.", meaning_ko=meaning, example_en=f"{headword}.", example_ko="x", frequency_rank=rank))
    db_session.flush()
    studied = db_session.scalars(select(Word).where(Word.headword == "apple")).one()
    db_session.add(UserWord(user_id=user.id, word_id=studied.id, next_review_date=today_kst(),
                            first_learned_at=now_utc(), last_reviewed_at=now_utc()))
    db_session.commit()
    body = start(client, scope="learned", question_count=10).json()
    assert body["question_count"] == 1
    item = items_in_db(db_session, body["exam_id"])[0]
    assert (item.source, item.word_ref_id, item.headword) == ("word", studied.id, "apple")


def test_other_members_words_never_appear(with_words, api_client, db_session):
    with_words.post("/api/auth/logout")
    api_client.post("/api/auth/signup", json={**OTHER_CREDENTIALS, **SIGNUP_CONSENT})
    api_client.post("/api/my-words", json={"headword": "mine", "meaning_ko": "내것"})
    exam_id = start(api_client, question_count=50).json()["exam_id"]
    assert [item.headword for item in items_in_db(db_session, exam_id)] == ["mine"]


# ---------- 제출·채점 (FR-025·026) ----------

def test_submit_all_correct_scores_100(with_words, db_session):
    exam_id = start(with_words, question_count=6).json()["exam_id"]
    result = with_words.post(f"/api/exams/{exam_id}/submit", json={"answers": correct_answers(db_session, exam_id)}).json()
    assert result["correct_count"] == 6 and result["score"] == 100 and result["question_count"] == 6
    assert all(item["is_correct"] for item in result["items"])


def test_submit_with_wrong_and_missing_answers(with_words, db_session):
    exam_id = start(with_words, question_count=4, format="short", direction="en_to_ko").json()["exam_id"]
    answers = correct_answers(db_session, exam_id)
    answers[0]["answer"] = "틀린답"  # 오답
    answers[1]["answer"] = "   "  # 공백 = 오답
    answers.pop()  # 한 문제는 아예 보내지 않음 = 오답
    result = with_words.post(f"/api/exams/{exam_id}/submit", json={"answers": answers}).json()
    assert result["correct_count"] == 1 and result["score"] == 25
    wrong = [item for item in result["items"] if not item["is_correct"]]
    assert len(wrong) == 3 and all(item["correct_answer"] for item in wrong)  # 틀린 문항은 정답을 보여 준다
    assert wrong[0]["user_answer"] == "틀린답" and wrong[1]["user_answer"] is None


def test_submit_saves_item_history_with_all_fields(with_words, db_session):
    exam_id = start(with_words, question_count=3, direction="mixed", format="mixed").json()["exam_id"]
    with_words.post(f"/api/exams/{exam_id}/submit", json={"answers": correct_answers(db_session, exam_id)})
    exam = db_session.get(Exam, exam_id)
    assert exam.status == "done" and exam.score == 100 and exam.exam_date == today_kst() and exam.finished_at is not None
    for item in items_in_db(db_session, exam_id):  # FR-026: 단어·형식·방향·정오·시각
        assert item.headword and item.format in ("short", "choice") and item.direction in ("en_to_ko", "ko_to_en")
        assert item.is_correct is True and item.answered_at is not None and item.source == "my_word"


def test_choice_answer_must_match_option_text(with_words, db_session):
    exam_id = start(with_words, question_count=1, format="choice", direction="en_to_ko").json()["exam_id"]
    item = items_in_db(db_session, exam_id)[0]
    wrong_option = next(c for c in __import__("json").loads(item.choices) if c != item.correct_answer)
    result = with_words.post(f"/api/exams/{exam_id}/submit", json={"answers": [{"item_id": item.id, "answer": wrong_option}]}).json()
    assert result["correct_count"] == 0 and result["items"][0]["user_answer"] == wrong_option


def test_second_submit_is_409_and_keeps_first_result(with_words, db_session):
    exam_id = start(with_words, question_count=2).json()["exam_id"]
    first = with_words.post(f"/api/exams/{exam_id}/submit", json={"answers": correct_answers(db_session, exam_id)})
    second = with_words.post(f"/api/exams/{exam_id}/submit", json={"answers": []})
    assert second.status_code == 409 and second.json()["error"]["code"] == "EXAM_ALREADY_FINISHED"
    assert with_words.get(f"/api/exams/{exam_id}").json()["score"] == first.json()["score"] == 100


def test_submit_rejects_unknown_or_duplicate_item_ids(with_words, db_session):
    exam_id = start(with_words, question_count=2).json()["exam_id"]
    real = correct_answers(db_session, exam_id)
    assert with_words.post(f"/api/exams/{exam_id}/submit", json={"answers": [{"item_id": 99999, "answer": "x"}]}).status_code == 422
    assert with_words.post(f"/api/exams/{exam_id}/submit", json={"answers": [real[0], real[0]]}).status_code == 422
    assert db_session.get(Exam, exam_id).status == "in_progress"  # 실패하면 시험은 그대로


def test_submit_rejects_too_long_answer(with_words, db_session):
    exam_id = start(with_words, question_count=1).json()["exam_id"]
    item_id = items_in_db(db_session, exam_id)[0].id
    assert with_words.post(f"/api/exams/{exam_id}/submit", json={"answers": [{"item_id": item_id, "answer": "가" * 201}]}).status_code == 422


# ---------- 권한 ----------

def test_other_member_cannot_see_or_submit_my_exam(with_words, api_client, db_session):
    exam_id = start(with_words, question_count=2).json()["exam_id"]
    answers = correct_answers(db_session, exam_id)
    with_words.post("/api/auth/logout")
    api_client.post("/api/auth/signup", json={**OTHER_CREDENTIALS, **SIGNUP_CONSENT})
    for response in (api_client.get(f"/api/exams/{exam_id}"), api_client.post(f"/api/exams/{exam_id}/submit", json={"answers": answers})):
        assert response.status_code == 404 and response.json()["error"]["code"] == "EXAM_NOT_FOUND"
    assert db_session.get(Exam, exam_id).status == "in_progress"
    assert api_client.get("/api/exams").json()["total_count"] == 0


def test_unknown_exam_is_404(with_words):
    assert with_words.get("/api/exams/999").status_code == 404


# ---------- 이력 목록 ----------

def test_list_shows_only_finished_exams_newest_first(with_words, db_session):
    first = start(with_words, question_count=2).json()["exam_id"]
    with_words.post(f"/api/exams/{first}/submit", json={"answers": correct_answers(db_session, first)})
    unfinished = start(with_words, question_count=2).json()["exam_id"]
    third = start(with_words, question_count=3, direction="ko_to_en", format="short", scope="my").json()["exam_id"]
    with_words.post(f"/api/exams/{third}/submit", json={"answers": []})
    listing = with_words.get("/api/exams").json()
    assert listing["total_count"] == 2 and [e["exam_id"] for e in listing["items"]] == [third, first]
    assert unfinished not in [e["exam_id"] for e in listing["items"]]
    newest = listing["items"][0]
    assert (newest["score"], newest["correct_count"], newest["question_count"]) == (0, 0, 3)
    assert (newest["direction"], newest["format"], newest["scope"]) == ("ko_to_en", "short", "my")


def test_get_unfinished_exam_is_409(with_words):
    exam_id = start(with_words, question_count=1).json()["exam_id"]
    response = with_words.get(f"/api/exams/{exam_id}")
    assert response.status_code == 409 and response.json()["error"]["code"] == "EXAM_NOT_FINISHED"


def test_get_finished_exam_shows_wrong_questions_and_answers(with_words, db_session):
    exam_id = start(with_words, question_count=2, format="short").json()["exam_id"]
    with_words.post(f"/api/exams/{exam_id}/submit", json={"answers": []})
    result = with_words.get(f"/api/exams/{exam_id}").json()
    assert result["score"] == 0 and all(item["correct_answer"] and not item["is_correct"] for item in result["items"])


# ---------- 단어를 지워도 기록 유지, 복습 일정에는 영향 없음 ----------

def test_deleting_my_word_keeps_exam_history(with_words, db_session):
    exam_id = start(with_words, question_count=6, format="short").json()["exam_id"]
    with_words.post(f"/api/exams/{exam_id}/submit", json={"answers": correct_answers(db_session, exam_id)})
    for word in db_session.scalars(select(MyWord)).all():
        with_words.delete(f"/api/my-words/{word.id}")
    result = with_words.get(f"/api/exams/{exam_id}").json()
    assert result["score"] == 100 and {item["prompt"] for item in result["items"]} <= {w for pair in WORDS for w in pair}


def test_exam_does_not_change_review_schedule(with_words, db_session):
    before = {w.id: (w.repetitions, w.interval_days, w.next_review_date) for w in db_session.scalars(select(MyWord))}
    exam_id = start(with_words, question_count=6).json()["exam_id"]
    with_words.post(f"/api/exams/{exam_id}/submit", json={"answers": correct_answers(db_session, exam_id)})
    db_session.expire_all()
    after = {w.id: (w.repetitions, w.interval_days, w.next_review_date) for w in db_session.scalars(select(MyWord))}
    assert before == after
    assert db_session.scalar(select(func.count()).select_from(ReviewLog)) == 0


# ---------- 출제 가중치에 쓰는 이력 ----------

def test_histories_count_only_finished_exams(with_words, db_session):
    user = db_session.scalar(select(User))
    done = start(with_words, question_count=6, format="short", direction="ko_to_en").json()["exam_id"]
    answers = correct_answers(db_session, done)
    answers[0]["answer"] = "wrongwrong"  # 한 문제는 틀림
    with_words.post(f"/api/exams/{done}/submit", json={"answers": answers})
    start(with_words, question_count=6)  # 풀다 만 시험: 이력에서 제외돼야 한다
    histories = exam_service._load_histories(db_session, user)
    assert len(histories) == 6
    assert sum(h.attempts for h in histories.values()) == 6 and sum(h.wrong for h in histories.values()) == 1
    assert {h.days_since_last for h in histories.values()} == {0}


def test_histories_days_since_last(with_words, db_session):
    user = db_session.scalar(select(User))
    exam_id = start(with_words, question_count=6).json()["exam_id"]
    with_words.post(f"/api/exams/{exam_id}/submit", json={"answers": correct_answers(db_session, exam_id)})
    exam = db_session.get(Exam, exam_id)
    exam.finished_at = now_utc() - timedelta(days=15)
    db_session.commit()
    assert {h.days_since_last for h in exam_service._load_histories(db_session, user).values()} == {15}
