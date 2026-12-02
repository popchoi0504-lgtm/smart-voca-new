# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 시험 통계 API 통합 테스트 (성적 추이·자주 틀리는 단어, 이슈 #26, VOCA-FR-032~034)
# 파일 위치: src/backend/tests/test_exam_stats.py
import zlib
from datetime import timedelta

import pytest
from sqlalchemy import select

from consent_helpers import SIGNUP_CONSENT
from app.core.timeutil import now_utc, to_kst, today_kst
from app.models.exam import Exam, ExamItem
from app.models.user import User

CREDENTIALS = {"email": "student@gmail.com", "password": "abcd1234"}
OTHER_CREDENTIALS = {"email": "other@gmail.com", "password": "abcd1234"}


@pytest.fixture
def client(api_client):
    assert api_client.post("/api/auth/signup", json={**CREDENTIALS, **SIGNUP_CONSENT}).status_code == 201
    return api_client


def me(db_session, email=CREDENTIALS["email"]) -> User:
    return db_session.scalar(select(User).where(User.email == email))


def add_exam(db_session, user, results, days_ago=0, status="done", minutes_ago=0):
    """시험 이력을 DB 에 직접 만든다. results: [(headword, 맞았는가, source, word_ref_id), ...] (source·번호는 생략 가능)"""
    moment = now_utc() - timedelta(days=days_ago, minutes=minutes_ago)
    correct = sum(1 for r in results if r[1])
    exam = Exam(
        user_id=user.id, question_count=len(results), direction="mixed", format="mixed", scope="all", status=status,
        correct_count=correct if status == "done" else None, score=None, created_at=moment,
        finished_at=moment if status == "done" else None, exam_date=to_kst(moment).date() if status == "done" else None,
    )
    db_session.add(exam)
    db_session.flush()
    for position, result in enumerate(results, start=1):
        headword, is_correct, *rest = result
        source = rest[0] if rest else "my_word"
        ref_id = rest[1] if len(rest) > 1 else zlib.crc32(headword.encode())  # 같은 영단어는 항상 같은 번호
        db_session.add(ExamItem(
            exam_id=exam.id, user_id=user.id, position=position, source=source, word_ref_id=ref_id, headword=headword,
            meaning_ko=f"{headword}뜻", direction="en_to_ko", format="short", correct_answer=f"{headword}뜻",
            user_answer=None, is_correct=is_correct, answered_at=moment,
        ))
    db_session.commit()
    return exam


# ---------- 로그인·파라미터 ----------

def test_stats_need_login(api_client):
    assert api_client.get("/api/progress/exam-trend").status_code == 401
    assert api_client.get("/api/progress/wrong-words").status_code == 401


@pytest.mark.parametrize("url", [
    "/api/progress/exam-trend?rounds=0", "/api/progress/exam-trend?rounds=101", "/api/progress/exam-trend?days=6",
    "/api/progress/exam-trend?days=367", "/api/progress/wrong-words?limit=0", "/api/progress/wrong-words?limit=51",
])
def test_bad_parameters_are_422(client, url):
    assert client.get(url).status_code == 422


# ---------- 성적 추이 (FR-032) ----------

def test_trend_is_empty_without_exams(client):
    assert client.get("/api/progress/exam-trend").json() == {"total_exam_count": 0, "rounds": [], "daily": []}


def test_trend_rounds_oldest_first_with_accuracy(client, db_session):
    user = me(db_session)
    first = add_exam(db_session, user, [("a", True), ("b", False)], days_ago=2)
    second = add_exam(db_session, user, [("a", True), ("b", True), ("c", True), ("d", False)], days_ago=1)
    body = client.get("/api/progress/exam-trend").json()
    assert body["total_exam_count"] == 2
    assert [(r["round"], r["exam_id"], r["correct_count"], r["question_count"], r["accuracy"]) for r in body["rounds"]] == [
        (1, first.id, 1, 2, 50), (2, second.id, 3, 4, 75),
    ]
    assert body["rounds"][1]["exam_date"] == (today_kst() - timedelta(days=1)).isoformat()


def test_trend_excludes_unfinished_exams(client, db_session):
    user = me(db_session)
    add_exam(db_session, user, [("a", True)])
    add_exam(db_session, user, [("a", False)], status="in_progress")
    body = client.get("/api/progress/exam-trend").json()
    assert body["total_exam_count"] == 1 and len(body["rounds"]) == 1 and body["daily"][0]["exam_count"] == 1


def test_trend_rounds_limit_keeps_latest_with_overall_numbers(client, db_session):
    user = me(db_session)
    for i in range(5):
        add_exam(db_session, user, [("a", True)], days_ago=5 - i)
    body = client.get("/api/progress/exam-trend?rounds=2").json()
    assert body["total_exam_count"] == 5 and [r["round"] for r in body["rounds"]] == [4, 5]


def test_trend_daily_sums_same_day_exams(client, db_session):
    user = me(db_session)
    add_exam(db_session, user, [("a", False)] * 5, minutes_ago=2)  # 5문제 0개
    add_exam(db_session, user, [(f"w{i}", True) for i in range(50)], minutes_ago=1)  # 50문제 50개
    (day,) = client.get("/api/progress/exam-trend").json()["daily"]
    assert (day["exam_count"], day["correct_count"], day["question_count"], day["accuracy"]) == (2, 50, 55, 91)


def test_trend_daily_respects_days_window(client, db_session):
    user = me(db_session)
    add_exam(db_session, user, [("a", True)], days_ago=30)
    add_exam(db_session, user, [("a", True)], days_ago=1)
    assert len(client.get("/api/progress/exam-trend?days=7").json()["daily"]) == 1
    assert len(client.get("/api/progress/exam-trend?days=90").json()["daily"]) == 2


def test_trend_never_mixes_other_members(client, db_session, api_client):
    add_exam(db_session, me(db_session), [("a", True)])
    api_client.post("/api/auth/logout")
    api_client.post("/api/auth/signup", json={**OTHER_CREDENTIALS, **SIGNUP_CONSENT})
    assert api_client.get("/api/progress/exam-trend").json()["total_exam_count"] == 0
    add_exam(db_session, me(db_session, OTHER_CREDENTIALS["email"]), [("x", False), ("y", False)])
    body = api_client.get("/api/progress/exam-trend").json()
    assert body["total_exam_count"] == 1 and body["rounds"][0]["accuracy"] == 0


# ---------- 자주 틀리는 단어 (FR-033) ----------

def test_wrong_words_empty_without_exams_or_mistakes(client, db_session):
    assert client.get("/api/progress/wrong-words").json() == {"items": []}
    add_exam(db_session, me(db_session), [("a", True), ("b", True)])
    assert client.get("/api/progress/wrong-words").json() == {"items": []}


def test_wrong_words_sorted_by_wrong_count_then_rate(client, db_session):
    user = me(db_session)
    add_exam(db_session, user, [("often", False), ("rare", False), ("rate", False)], days_ago=3)
    add_exam(db_session, user, [("often", False), ("rare", True), ("rate", True)], days_ago=2)
    add_exam(db_session, user, [("often", False), ("rare", True)], days_ago=1)
    items = client.get("/api/progress/wrong-words").json()["items"]
    assert [(i["headword"], i["attempts"], i["wrong_count"], i["wrong_rate"]) for i in items] == [
        ("often", 3, 3, 100), ("rate", 2, 1, 50), ("rare", 3, 1, 33),
    ]
    assert items[0]["meaning_ko"] == "often뜻" and items[0]["source"] == "my_word"


def test_wrong_words_ignores_unfinished_exams(client, db_session):
    user = me(db_session)
    add_exam(db_session, user, [("a", False)], status="in_progress")
    assert client.get("/api/progress/wrong-words").json()["items"] == []


def test_wrong_words_limit(client, db_session):
    user = me(db_session)
    add_exam(db_session, user, [(f"w{i}", False) for i in range(5)])
    assert len(client.get("/api/progress/wrong-words?limit=3").json()["items"]) == 3


def test_wrong_words_same_headword_different_source_counted_separately(client, db_session):
    user = me(db_session)
    add_exam(db_session, user, [("apple", False, "word", 1), ("apple", False, "my_word", 1)])
    items = client.get("/api/progress/wrong-words").json()["items"]
    assert sorted((i["source"], i["wrong_count"]) for i in items) == [("my_word", 1), ("word", 1)]


def test_wrong_words_keep_latest_snapshot_text(client, db_session):
    """같은 단어를 시험마다 다른 뜻으로 복사해 뒀다면 가장 최근 시험의 영단어·뜻이 보인다."""
    user = me(db_session)
    add_exam(db_session, user, [("fix", False, "my_word", 7)], days_ago=2)
    newer = add_exam(db_session, user, [("fixed", False, "my_word", 7)], days_ago=1)
    item = db_session.scalar(select(ExamItem).where(ExamItem.exam_id == newer.id))
    item.meaning_ko = "새 뜻"
    db_session.commit()
    (row,) = client.get("/api/progress/wrong-words").json()["items"]
    assert (row["headword"], row["meaning_ko"], row["attempts"], row["wrong_count"]) == ("fixed", "새 뜻", 2, 2)


def test_wrong_words_never_mix_other_members(client, db_session, api_client):
    add_exam(db_session, me(db_session), [("mine", False)])
    api_client.post("/api/auth/logout")
    api_client.post("/api/auth/signup", json={**OTHER_CREDENTIALS, **SIGNUP_CONSENT})
    assert api_client.get("/api/progress/wrong-words").json()["items"] == []
