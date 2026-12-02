# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 시험 표(exams·exam_items) 제약과 탈퇴 시 삭제 테스트 (시험 설계서 3장, 이슈 #25)
# 파일 위치: src/backend/tests/test_exam_models.py
import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from consent_helpers import SIGNUP_CONSENT
from app.models.exam import Exam, ExamItem
from app.models.user import User

PASSWORD = "Abcd1234x"


def make_user(db_session, email="exam.person@gmail.com") -> User:
    user = User(email=email, password_hash="x")
    db_session.add(user)
    db_session.commit()
    return user


def make_exam(db_session, user, **override) -> Exam:
    values = dict(user_id=user.id, question_count=10, direction="mixed", format="mixed", scope="all")
    values.update(override)
    exam = Exam(**values)
    db_session.add(exam)
    db_session.commit()
    return exam


def make_item(db_session, exam, position=1, **override) -> ExamItem:
    values = dict(
        exam_id=exam.id, user_id=exam.user_id, position=position, source="my_word", word_ref_id=7,
        headword="apple", meaning_ko="사과", direction="en_to_ko", format="short", correct_answer="사과",
    )
    values.update(override)
    item = ExamItem(**values)
    db_session.add(item)
    db_session.commit()
    return item


def count(db_session, model) -> int:
    db_session.expire_all()
    return db_session.scalar(select(func.count()).select_from(model))


# ---------- 기본 저장 ----------

def test_exam_defaults_to_in_progress_and_item_is_ungraded(db_session):
    exam = make_exam(db_session, make_user(db_session))
    item = make_item(db_session, exam)
    assert exam.status == "in_progress" and exam.score is None and exam.finished_at is None
    assert exam.created_at is not None
    assert item.is_correct is None and item.user_answer is None and item.answered_at is None


def test_choice_item_keeps_choices_text(db_session):
    exam = make_exam(db_session, make_user(db_session))
    item = make_item(db_session, exam, format="choice", choices='["사과","배","귤","감"]')
    assert item.choices == '["사과","배","귤","감"]'


# ---------- 잘못된 값은 DB 가 막는다 ----------

@pytest.mark.parametrize("override", [
    {"question_count": 0}, {"question_count": 51}, {"direction": "random"}, {"format": "ox"}, {"scope": "everything"},
    {"status": "paused"}, {"score": 101}, {"score": -1},
])
def test_exam_rejects_bad_values(db_session, override):
    user = make_user(db_session)
    with pytest.raises(IntegrityError):
        make_exam(db_session, user, **override)
    db_session.rollback()


@pytest.mark.parametrize("override", [
    {"position": 0}, {"source": "other"}, {"direction": "mixed"}, {"format": "mixed"},
    {"format": "choice"},  # 4지선다인데 보기가 없음
    {"format": "short", "choices": '["a","b","c","d"]'},  # 단답형인데 보기가 있음
])
def test_item_rejects_bad_values(db_session, override):
    exam = make_exam(db_session, make_user(db_session))
    with pytest.raises(IntegrityError):
        make_item(db_session, exam, **override)
    db_session.rollback()


def test_item_position_is_unique_per_exam(db_session):
    exam = make_exam(db_session, make_user(db_session))
    make_item(db_session, exam, position=1)
    with pytest.raises(IntegrityError):
        make_item(db_session, exam, position=1)
    db_session.rollback()
    other_exam = make_exam(db_session, db_session.get(User, exam.user_id))
    make_item(db_session, other_exam, position=1)  # 다른 시험이면 같은 번호를 쓸 수 있다


def test_deleting_my_word_does_not_affect_items(db_session):
    """문항은 단어를 FK 로 가리키지 않고 복사해 둔다: 가리키던 단어가 없어도 기록이 그대로 남는다."""
    exam = make_exam(db_session, make_user(db_session))
    item = make_item(db_session, exam, word_ref_id=99999)  # 존재하지 않는 단어 번호여도 저장된다
    assert item.headword == "apple" and item.meaning_ko == "사과"


# ---------- 탈퇴 ----------

def test_withdraw_deletes_exams_and_items_of_that_user_only(api_client, db_session):
    assert api_client.post("/api/auth/signup", json={"email": "leave@gmail.com", "password": PASSWORD, **SIGNUP_CONSENT}).status_code == 201
    leaver = db_session.scalar(select(User).where(User.email == "leave@gmail.com"))
    stayer = make_user(db_session, "stay@gmail.com")
    for user in (leaver, stayer):
        make_item(db_session, make_exam(db_session, user))
    assert count(db_session, Exam) == 2 and count(db_session, ExamItem) == 2

    response = api_client.post("/api/me/withdraw", json={"password": PASSWORD, "confirm_text": "탈퇴합니다"})
    assert response.status_code == 204
    assert count(db_session, Exam) == 1 and count(db_session, ExamItem) == 1
    assert db_session.scalar(select(Exam.user_id)) == stayer.id
