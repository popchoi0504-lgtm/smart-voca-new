# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 시험 시작(출제)·제출(채점)·이력의 업무 규칙 (시험 설계서 4~6장, 이슈 #25, VOCA-FR-021~026)
# 파일 위치: src/backend/app/services/exam_service.py
import json
import logging
from random import Random

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.timeutil import now_utc, to_kst, today_kst
from app.core_logic import exam_picker
from app.core_logic.exam_picker import Candidate, WordHistory
from app.models.exam import Exam, ExamItem
from app.models.my_word import MyWord
from app.models.user import User
from app.models.user_word import UserWord
from app.models.word import Word
from app.schemas.exam import (
    ExamCreateRequest, ExamListResponse, ExamQuestion, ExamResultItem, ExamResultResponse, ExamStartResponse,
    ExamSubmitRequest, ExamSummary,
)

logger = logging.getLogger("smart_voca.exam")

PAGE_SIZE = 20
SHARED_FALLBACK_SIZE = 100  # 보기로 쓸 단어가 모자랄 때 공용 단어에서 가져올 개수


def _not_found() -> AppError:
    return AppError(404, "EXAM_NOT_FOUND", "시험을 찾을 수 없어요.")


# ---------- 출제 ----------

def _collect_candidates(db: Session, user: User, scope: str) -> list[Candidate]:
    """시험 범위(my/learned/all)에 해당하는 단어를 모은다. 내 것이 아닌 단어는 절대 들어오지 않는다."""
    candidates: list[Candidate] = []
    if scope in ("my", "all"):
        for word in db.scalars(select(MyWord).where(MyWord.user_id == user.id)):
            candidates.append(Candidate("my_word", word.id, word.headword, word.meaning_ko))
    if scope in ("learned", "all"):
        rows = db.execute(
            select(Word).join(UserWord, UserWord.word_id == Word.id).where(UserWord.user_id == user.id)
        ).scalars()
        for word in rows:
            candidates.append(Candidate("word", word.id, word.headword, word.meaning_ko))
    return candidates


def _load_histories(db: Session, user: User) -> dict[tuple[str, int], WordHistory]:
    """끝난 시험(done)에서 단어별로 몇 번 풀고 몇 번 틀렸는지, 마지막으로 푼 지 며칠 됐는지 센다. 미완료 시험은 뺀다."""
    wrong_count = func.sum(case((ExamItem.is_correct.is_(False), 1), else_=0))
    rows = db.execute(
        select(ExamItem.source, ExamItem.word_ref_id, func.count(), wrong_count, func.max(Exam.finished_at))
        .join(Exam, Exam.id == ExamItem.exam_id)
        .where(ExamItem.user_id == user.id, Exam.status == "done")
        .group_by(ExamItem.source, ExamItem.word_ref_id)
    ).all()
    today = today_kst()
    return {
        (source, ref_id): WordHistory(
            attempts=attempts, wrong=int(wrong or 0), days_since_last=(today - to_kst(last).date()).days
        )
        for source, ref_id, attempts, wrong, last in rows
    }


def _answer_of(candidate: Candidate, direction: str) -> str:
    return exam_picker.question_and_answer(candidate, direction)[1]


def start_exam(db: Session, user: User, body: ExamCreateRequest, rng: Random | None = None) -> ExamStartResponse:
    """시험을 만든다. 단어를 가중치로 뽑고, 문항마다 방향·형식·보기를 정해 저장한 뒤 정답 없는 문제 목록을 돌려준다."""
    rng = rng or Random()
    candidates = _collect_candidates(db, user, body.scope)
    if not candidates:
        raise AppError(422, "EXAM_NO_WORDS", "시험 볼 단어가 없어요. 먼저 단어를 등록하거나 공부해 보세요.")

    picked = exam_picker.pick_words(candidates, _load_histories(db, user), body.question_count, rng)
    rng.shuffle(picked)  # 가중치가 큰 단어가 항상 앞 번호가 되지 않게 섞는다

    shared_fallback: list[Candidate] | None = None  # 보기가 모자랄 때만 한 번 불러온다

    def other_candidates(target: Candidate) -> list[Candidate]:
        nonlocal shared_fallback
        others = [c for c in candidates if c.key != target.key]
        if len(others) >= exam_picker.CHOICE_COUNT + 2:  # 중복 글자가 있을 수 있어 여유를 둔다
            return others
        if shared_fallback is None:
            rows = db.scalars(select(Word).order_by(func.random()).limit(SHARED_FALLBACK_SIZE)).all()
            shared_fallback = [Candidate("word", w.id, w.headword, w.meaning_ko) for w in rows]
        return others + [c for c in shared_fallback if c.key != target.key and c not in others]

    exam = Exam(
        user_id=user.id, question_count=len(picked), direction=body.direction, format=body.format, scope=body.scope
    )
    db.add(exam)
    db.flush()  # exam.id 를 받으려고

    items: list[ExamItem] = []
    for position, candidate in enumerate(picked, start=1):
        direction = exam_picker.decide_direction(body.direction, rng)
        format_ = exam_picker.decide_format(body.format, rng, True)
        correct = _answer_of(candidate, direction)
        choices = None
        if format_ == "choice":
            choices = exam_picker.build_choices(
                correct, [_answer_of(other, direction) for other in other_candidates(candidate)], rng
            )
            if choices is None:  # 오답 보기를 못 만들면 단답형으로 낸다
                format_ = "short"
        items.append(ExamItem(
            exam_id=exam.id, user_id=user.id, position=position, source=candidate.source, word_ref_id=candidate.ref_id,
            headword=candidate.headword, meaning_ko=candidate.meaning_ko, direction=direction, format=format_,
            choices=json.dumps(choices, ensure_ascii=False) if choices else None, correct_answer=correct,
        ))
    db.add_all(items)
    db.commit()
    logger.info("시험 시작 user_id=%s exam_id=%s 문항=%s", user.id, exam.id, len(items))

    notice = None
    if len(picked) < body.question_count:
        notice = f"단어가 {len(picked)}개뿐이라 {len(picked)}문제만 출제했어요."
    return ExamStartResponse(
        exam_id=exam.id, requested_count=body.question_count, question_count=len(items), notice=notice,
        items=[_to_question(item) for item in items],
    )


def _prompt_of(item: ExamItem) -> str:
    return item.headword if item.direction == "en_to_ko" else item.meaning_ko


def _choices_of(item: ExamItem) -> list[str] | None:
    return json.loads(item.choices) if item.choices else None


def _to_question(item: ExamItem) -> ExamQuestion:
    return ExamQuestion(
        item_id=item.id, position=item.position, direction=item.direction, format=item.format,
        prompt=_prompt_of(item), choices=_choices_of(item),
    )


# ---------- 제출·채점 ----------

def _get_own_exam(db: Session, user: User, exam_id: int) -> Exam:
    exam = db.get(Exam, exam_id)
    if exam is None or exam.user_id != user.id:
        raise _not_found()  # 남의 시험도 같은 응답: 존재 여부를 알려 주지 않는다
    return exam


def _to_result(db: Session, exam: Exam) -> ExamResultResponse:
    items = db.scalars(select(ExamItem).where(ExamItem.exam_id == exam.id).order_by(ExamItem.position)).all()
    return ExamResultResponse(
        exam_id=exam.id, question_count=exam.question_count, correct_count=exam.correct_count or 0,
        score=exam.score or 0, finished_at=to_kst(exam.finished_at),
        items=[
            ExamResultItem(
                position=item.position, direction=item.direction, format=item.format, prompt=_prompt_of(item),
                choices=_choices_of(item), user_answer=item.user_answer, correct_answer=item.correct_answer,
                is_correct=bool(item.is_correct),
            )
            for item in items
        ],
    )


def submit_exam(db: Session, user: User, exam_id: int, body: ExamSubmitRequest) -> ExamResultResponse:
    """답을 한꺼번에 받아 서버가 채점하고, 문항마다 정오와 시각을 저장한다. 한 시험은 한 번만 제출할 수 있다."""
    exam = _get_own_exam(db, user, exam_id)
    if exam.status == "done":
        raise AppError(409, "EXAM_ALREADY_FINISHED", "이미 제출한 시험이에요.")
    items = db.scalars(select(ExamItem).where(ExamItem.exam_id == exam.id)).all()

    answers: dict[int, str | None] = {}
    valid_ids = {item.id for item in items}
    for entry in body.answers:
        if entry.item_id not in valid_ids or entry.item_id in answers:
            raise AppError(422, "EXAM_BAD_ANSWER", "이 시험에 없는 문제이거나 같은 문제에 두 번 답했어요.")
        answers[entry.item_id] = entry.answer

    moment = now_utc()
    correct_count = 0
    for item in items:
        answer = answers.get(item.id)
        item.user_answer = answer.strip() if answer and answer.strip() else None
        item.is_correct = exam_picker.grade(item.format, item.direction, answer, item.correct_answer)
        item.answered_at = moment
        correct_count += item.is_correct
    exam.status = "done"
    exam.correct_count = correct_count
    exam.score = exam_picker.calculate_score(correct_count, len(items))
    exam.finished_at = moment
    exam.exam_date = to_kst(moment).date()
    db.commit()
    logger.info("시험 제출 user_id=%s exam_id=%s 점수=%s", user.id, exam.id, exam.score)
    return _to_result(db, exam)


# ---------- 이력 ----------

def list_exams(db: Session, user: User, page: int) -> ExamListResponse:
    """끝난 시험만 최신순으로. 풀다 만 시험은 보이지 않는다."""
    conditions = [Exam.user_id == user.id, Exam.status == "done"]
    total = db.scalar(select(func.count()).select_from(Exam).where(*conditions)) or 0
    exams = db.scalars(
        select(Exam).where(*conditions).order_by(Exam.finished_at.desc(), Exam.id.desc())
        .limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE)
    ).all()
    return ExamListResponse(
        total_count=total, page=page, page_size=PAGE_SIZE,
        items=[
            ExamSummary(
                exam_id=e.id, exam_date=e.exam_date, finished_at=to_kst(e.finished_at), question_count=e.question_count,
                correct_count=e.correct_count or 0, score=e.score or 0, direction=e.direction, format=e.format,
                scope=e.scope,
            )
            for e in exams
        ],
    )


def get_exam_result(db: Session, user: User, exam_id: int) -> ExamResultResponse:
    exam = _get_own_exam(db, user, exam_id)
    if exam.status != "done":
        raise AppError(409, "EXAM_NOT_FINISHED", "아직 제출하지 않은 시험이에요.")
    return _to_result(db, exam)
