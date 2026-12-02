# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 시험 통계(성적 추이·자주 틀리는 단어)를 시험 이력에서 계산하는 서비스 (이슈 #26, VOCA-FR-032~034)
# 파일 위치: src/backend/app/services/exam_stats_service.py
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.timeutil import today_kst
from app.core_logic.exam_stats import ExamRecord, WordStat, build_daily, build_rounds, rank_wrong_words
from app.models.exam import Exam, ExamItem
from app.models.user import User
from app.schemas.exam_stats import ExamDailyItem, ExamRoundItem, ExamTrendResponse, WrongWordItem, WrongWordsResponse


def get_exam_trend(db: Session, user: User, rounds: int, days: int) -> ExamTrendResponse:
    """내 시험 성적 추이. 합계를 따로 저장하지 않고 요청할 때마다 exams 이력에서 계산한다(FR-034). 끝난 시험만 쓴다."""
    rows = db.execute(
        select(Exam.id, Exam.exam_date, Exam.correct_count, Exam.question_count)
        .where(Exam.user_id == user.id, Exam.status == "done")
        .order_by(Exam.finished_at, Exam.id)  # 오래된 시험 → 최근 시험
    ).all()
    records = [ExamRecord(exam_id, exam_date, correct or 0, total) for exam_id, exam_date, correct, total in rows]
    return ExamTrendResponse(
        total_exam_count=len(records),
        rounds=[ExamRoundItem(**vars(stat)) for stat in build_rounds(records, rounds)],
        daily=[ExamDailyItem(**vars(stat)) for stat in build_daily(records, today_kst(), days)],
    )


def get_wrong_words(db: Session, user: User, limit: int) -> WrongWordsResponse:
    """자주 틀리는 단어 상위 limit 개. 끝난 시험의 문항을 단어별로 묶어 센다(FR-033·034)."""
    is_wrong = ExamItem.is_correct.is_(False)
    rows = db.execute(
        select(
            ExamItem.source, ExamItem.word_ref_id, func.count(), func.sum(case((is_wrong, 1), else_=0)),
            func.max(case((is_wrong, ExamItem.id), else_=0)), func.max(ExamItem.id),
        )
        .join(Exam, Exam.id == ExamItem.exam_id)
        .where(ExamItem.user_id == user.id, Exam.status == "done")
        .group_by(ExamItem.source, ExamItem.word_ref_id)
    ).all()

    latest_item_id: dict[tuple[str, int], int] = {}  # 단어 → 가장 최근 문항 번호(영단어·뜻의 복사본을 읽을 곳)
    stats = []
    for source, ref_id, attempts, wrong, last_wrong_id, newest_id in rows:
        latest_item_id[(source, ref_id)] = newest_id
        stats.append(WordStat(source, ref_id, "", "", attempts, int(wrong or 0), last_wrong_id or 0))
    ranked = rank_wrong_words(stats, limit)

    # 순위에 든 단어만 영단어·뜻을 읽는다. 내 단어를 지우거나 고쳤어도 시험 당시 복사본이 보인다
    snapshots = {
        item.id: item
        for item in db.scalars(select(ExamItem).where(ExamItem.id.in_([latest_item_id[(w.source, w.word_ref_id)] for w in ranked])))
    }
    return WrongWordsResponse(items=[
        WrongWordItem(
            source=word.source, word_ref_id=word.word_ref_id,
            headword=snapshots[latest_item_id[(word.source, word.word_ref_id)]].headword,
            meaning_ko=snapshots[latest_item_id[(word.source, word.word_ref_id)]].meaning_ko,
            attempts=word.attempts, wrong_count=word.wrong_count, wrong_rate=word.wrong_rate,
        )
        for word in ranked
    ])
