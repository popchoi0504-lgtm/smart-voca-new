# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 설정 확장(복습 비율·시험 기본값) 저장·유지·검사 테스트 (이슈 #28, VOCA-FR-061·062)
# 파일 위치: src/backend/tests/test_settings.py
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from consent_helpers import SIGNUP_CONSENT
from app.models.user import User

CREDENTIALS = {"email": "student@gmail.com", "password": "abcd1234"}
OTHER_CREDENTIALS = {"email": "other@gmail.com", "password": "abcd1234"}
DEFAULTS = {"daily_new_limit": 10, "review_ratio_percent": 30, "exam_question_count": 10,
            "exam_direction": "mixed", "exam_format": "mixed"}


@pytest.fixture
def client(api_client):
    assert api_client.post("/api/auth/signup", json={**CREDENTIALS, **SIGNUP_CONSENT}).status_code == 201
    return api_client


def settings_of(response_or_user):
    user = response_or_user.json()["user"] if hasattr(response_or_user, "json") else response_or_user
    return {name: user[name] for name in DEFAULTS}


def patch(client, **body):
    return client.patch("/api/me/settings", json=body)


# ---------- 기본값 ----------

def test_new_member_gets_defaults_everywhere(client, api_client):
    assert settings_of(client.get("/api/auth/me")) == DEFAULTS
    api_client.post("/api/auth/logout")
    signup = api_client.post("/api/auth/signup", json={**OTHER_CREDENTIALS, **SIGNUP_CONSENT})
    assert settings_of(signup.json()["user"]) == DEFAULTS


# ---------- 저장·유지 (FR-062) ----------

def test_all_settings_can_be_saved_at_once(client):
    response = patch(client, daily_new_limit=20, review_ratio_percent=10, exam_question_count=15,
                     exam_direction="en_to_ko", exam_format="choice")
    assert response.status_code == 200
    expected = {"daily_new_limit": 20, "review_ratio_percent": 10, "exam_question_count": 15,
                "exam_direction": "en_to_ko", "exam_format": "choice"}
    assert settings_of(response) == expected
    assert settings_of(client.get("/api/auth/me")) == expected


def test_settings_persist_after_logout_and_login(client, api_client):
    patch(client, review_ratio_percent=45, exam_direction="ko_to_en")
    api_client.post("/api/auth/logout")
    assert api_client.get("/api/auth/me").status_code == 401
    assert api_client.post("/api/auth/login", json=CREDENTIALS).status_code == 200
    me = settings_of(api_client.get("/api/auth/me"))
    assert me["review_ratio_percent"] == 45 and me["exam_direction"] == "ko_to_en"


def test_settings_are_stored_in_the_database(client, db_session):
    patch(client, exam_question_count=7, exam_format="short")
    user = db_session.scalar(select(User))
    assert (user.exam_question_count, user.exam_format) == (7, "short")


def test_only_sent_fields_change(client):
    patch(client, daily_new_limit=25, exam_format="choice")
    response = patch(client, review_ratio_percent=0)
    assert settings_of(response) == {**DEFAULTS, "daily_new_limit": 25, "exam_format": "choice", "review_ratio_percent": 0}


def test_existing_style_request_with_only_daily_limit_still_works(client):
    assert settings_of(patch(client, daily_new_limit=3)) == {**DEFAULTS, "daily_new_limit": 3}


def test_settings_are_per_account(client, api_client):
    patch(client, review_ratio_percent=50, exam_question_count=40)
    api_client.post("/api/auth/logout")
    api_client.post("/api/auth/signup", json={**OTHER_CREDENTIALS, **SIGNUP_CONSENT})
    assert settings_of(api_client.get("/api/auth/me")) == DEFAULTS
    patch(api_client, review_ratio_percent=5)
    api_client.post("/api/auth/logout")
    api_client.post("/api/auth/login", json=CREDENTIALS)
    me = settings_of(api_client.get("/api/auth/me"))
    assert me["review_ratio_percent"] == 50 and me["exam_question_count"] == 40


def test_settings_need_login(api_client):
    assert api_client.patch("/api/me/settings", json={"review_ratio_percent": 10}).status_code == 401


# ---------- 값 검사 ----------

@pytest.mark.parametrize("body", [
    {},  # 빈 요청
    {"review_ratio_percent": -1}, {"review_ratio_percent": 51}, {"review_ratio_percent": "30"}, {"review_ratio_percent": 30.5},
    {"review_ratio_percent": True},
    {"exam_question_count": 0}, {"exam_question_count": 51}, {"exam_question_count": "10"},
    {"exam_direction": "both"}, {"exam_direction": ""}, {"exam_format": "essay"}, {"exam_format": 1},
    {"daily_new_limit": 0}, {"daily_new_limit": 51},
    {"review_ratio_percent": None}, {"exam_direction": None}, {"daily_new_limit": None},
])
def test_bad_values_are_rejected_and_nothing_changes(client, body):
    assert patch(client, **body).status_code == 422
    assert settings_of(client.get("/api/auth/me")) == DEFAULTS


@pytest.mark.parametrize("body", [
    {"review_ratio_percent": 0}, {"review_ratio_percent": 50},
    {"exam_question_count": 1}, {"exam_question_count": 50},
    {"exam_direction": "ko_to_en"}, {"exam_format": "short"},
])
def test_boundary_values_are_accepted(client, body):
    assert patch(client, **body).status_code == 200


def test_one_bad_field_rejects_the_whole_request(client):
    assert patch(client, daily_new_limit=30, review_ratio_percent=99).status_code == 422
    assert settings_of(client.get("/api/auth/me")) == DEFAULTS  # 좋은 칸(30)도 저장되지 않는다


def test_unknown_field_is_ignored_not_saved(client):
    assert patch(client, review_ratio_percent=20, is_premium=True).status_code == 200
    assert client.get("/api/auth/me").json()["user"]["is_premium"] is False


# ---------- DB 제약 (서버 코드가 틀려도 DB 가 막는다) ----------

@pytest.mark.parametrize("column,value", [
    ("review_ratio_percent", 51), ("review_ratio_percent", -1), ("exam_question_count", 0), ("exam_question_count", 51),
    ("exam_direction", "both"), ("exam_format", "essay"),
])
def test_database_constraints_reject_bad_values(db_session, column, value):
    user = User(email="x@gmail.com", password_hash="x")
    setattr(user, column, value)
    db_session.add(user)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
