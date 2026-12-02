# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 시험 통계 계산: 회차별·날짜별 정답률, 자주 틀리는 단어 순위 (순수 함수: DB·화면을 모른다)
# 파일 위치: src/backend/app/core_logic/exam_stats.py (시험 통계 설계서 2장, 이슈 #26, VOCA-FR-032·033)
from dataclasses import dataclass
from datetime import date, timedelta

from app.core_logic.exam_picker import calculate_score


@dataclass(frozen=True)
class ExamRecord:
    """끝난 시험 1회의 요약. 서비스가 DB 에서 읽어 순서대로(오래된 시험 → 최근 시험) 넘겨 준다."""

    exam_id: int
    exam_date: date  # 제출한 한국 날짜
    correct_count: int
    question_count: int


@dataclass(frozen=True)
class RoundStat:
    round: int  # 내 전체 시험 중 몇 번째(1부터)
    exam_id: int
    exam_date: date
    correct_count: int
    question_count: int
    accuracy: int  # 정답률 0~100


@dataclass(frozen=True)
class DailyStat:
    date: date
    exam_count: int
    correct_count: int
    question_count: int
    accuracy: int


@dataclass(frozen=True)
class WordStat:
    """단어 하나의 시험 기록 합계. last_wrong_order 는 마지막으로 틀린 문항의 번호(클수록 최근)."""

    source: str
    word_ref_id: int
    headword: str
    meaning_ko: str
    attempts: int
    wrong_count: int
    last_wrong_order: int


@dataclass(frozen=True)
class WrongWord:
    source: str
    word_ref_id: int
    headword: str
    meaning_ko: str
    attempts: int
    wrong_count: int
    wrong_rate: int  # 오답률 0~100


def build_rounds(records: list[ExamRecord], limit: int) -> list[RoundStat]:
    """회차별 정답률. 회차 번호는 전체 시험 기준으로 붙이고(오래된 시험이 1회), 최근 limit 개만 돌려준다."""
    rounds = [
        RoundStat(
            round=number, exam_id=record.exam_id, exam_date=record.exam_date, correct_count=record.correct_count,
            question_count=record.question_count, accuracy=calculate_score(record.correct_count, record.question_count),
        )
        for number, record in enumerate(records, start=1)
    ]
    return rounds[-limit:] if limit > 0 else []


def build_daily(records: list[ExamRecord], today: date, days: int) -> list[DailyStat]:
    """날짜별 정답률(오래된 날 → 최근 날). 오늘 포함 최근 days 일 안의 날만, 시험 본 날만 담는다.

    정답률은 그날 정답 수의 합 ÷ 문제 수의 합이다. 시험별 정답률을 평균 내면 문제 수가 적은 시험이 부당하게 크게 반영된다.
    """
    start = today - timedelta(days=days - 1)
    totals: dict[date, list[int]] = {}  # 날짜 → [시험 수, 정답 합, 문제 합]
    for record in records:
        if not start <= record.exam_date <= today:
            continue
        bucket = totals.setdefault(record.exam_date, [0, 0, 0])
        bucket[0] += 1
        bucket[1] += record.correct_count
        bucket[2] += record.question_count
    return [
        DailyStat(date=day, exam_count=exams, correct_count=correct, question_count=questions,
                  accuracy=calculate_score(correct, questions))
        for day, (exams, correct, questions) in sorted(totals.items())
    ]


def rank_wrong_words(stats: list[WordStat], limit: int) -> list[WrongWord]:
    """자주 틀리는 단어 상위 limit 개. 한 번도 안 틀린 단어는 뺀다.

    정렬: 틀린 횟수 많은 순 → 오답률 높은 순 → 최근에 틀린 순.
    오답률은 정수 퍼센트로 반올림하기 전의 분수로 비교해, 반올림 때문에 순서가 뒤집히지 않게 한다.
    """
    wrong_only = [stat for stat in stats if stat.wrong_count >= 1 and stat.attempts >= 1]
    wrong_only.sort(key=lambda s: (-s.wrong_count, -(s.wrong_count / s.attempts), -s.last_wrong_order))
    return [
        WrongWord(
            source=s.source, word_ref_id=s.word_ref_id, headword=s.headword, meaning_ko=s.meaning_ko,
            attempts=s.attempts, wrong_count=s.wrong_count, wrong_rate=calculate_score(s.wrong_count, s.attempts),
        )
        for s in wrong_only[: max(limit, 0)]
    ]
