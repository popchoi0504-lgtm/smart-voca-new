# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 시험 통계 순수 계산 테스트 (DB 없음, 시험 통계 설계서 2장, 이슈 #26)
# 파일 위치: src/backend/tests/test_exam_stats_rules.py
from datetime import date

from app.core_logic.exam_stats import ExamRecord, WordStat, build_daily, build_rounds, rank_wrong_words

TODAY = date(2026, 12, 2)


def record(exam_id, day, correct, total):
    return ExamRecord(exam_id, day, correct, total)


def word(headword, attempts, wrong, last_wrong_order=1, source="my_word", ref_id=None):
    return WordStat(source, ref_id or hash(headword) % 1000, headword, f"{headword}뜻", attempts, wrong, last_wrong_order)


# ---------- 회차별 ----------

def test_rounds_are_numbered_from_oldest_and_have_accuracy():
    records = [record(11, date(2026, 11, 30), 5, 10), record(12, date(2026, 12, 1), 8, 10)]
    rounds = build_rounds(records, 20)
    assert [(r.round, r.exam_id, r.accuracy) for r in rounds] == [(1, 11, 50), (2, 12, 80)]
    assert (rounds[1].correct_count, rounds[1].question_count, rounds[1].exam_date) == (8, 10, date(2026, 12, 1))


def test_rounds_keep_only_latest_limit_but_numbers_stay_overall():
    records = [record(i, TODAY, i % 3, 3) for i in range(1, 6)]  # 시험 5개
    rounds = build_rounds(records, 2)
    assert [(r.round, r.exam_id) for r in rounds] == [(4, 4), (5, 5)]  # 4회차, 5회차 그대로


def test_rounds_empty_and_zero_limit():
    assert build_rounds([], 20) == []
    assert build_rounds([record(1, TODAY, 1, 1)], 0) == []


# ---------- 날짜별 ----------

def test_daily_uses_sum_not_average_of_accuracies():
    """5문제 0개 + 50문제 50개: 시험별 평균이면 50%, 합 기준이면 91%(50/55)."""
    records = [record(1, TODAY, 0, 5), record(2, TODAY, 50, 50)]
    (day,) = build_daily(records, TODAY, 90)
    assert (day.exam_count, day.correct_count, day.question_count, day.accuracy) == (2, 50, 55, 91)


def test_daily_groups_by_date_sorted_and_skips_empty_days():
    records = [
        record(1, date(2026, 12, 2), 1, 2), record(2, date(2026, 11, 28), 3, 4), record(3, date(2026, 12, 2), 1, 2),
    ]
    days = build_daily(records, TODAY, 90)
    assert [d.date for d in days] == [date(2026, 11, 28), date(2026, 12, 2)]  # 빈 날(11/29~12/1)은 없다
    assert [(d.exam_count, d.accuracy) for d in days] == [(1, 75), (2, 50)]


def test_daily_limits_to_recent_days_inclusive():
    records = [record(1, date(2026, 11, 25), 1, 1), record(2, date(2026, 11, 26), 1, 1), record(3, date(2026, 12, 2), 1, 1)]
    days = build_daily(records, TODAY, 7)  # 11/26 ~ 12/2
    assert [d.date for d in days] == [date(2026, 11, 26), date(2026, 12, 2)]


def test_daily_ignores_future_dates_and_empty():
    assert build_daily([record(1, date(2026, 12, 3), 1, 1)], TODAY, 90) == []
    assert build_daily([], TODAY, 90) == []


# ---------- 자주 틀리는 단어 ----------

def test_wrong_words_excludes_never_wrong():
    ranked = rank_wrong_words([word("a", 3, 0), word("b", 2, 1)], 10)
    assert [w.headword for w in ranked] == ["b"]


def test_wrong_words_sorted_by_count_then_rate_then_recent():
    stats = [
        word("few-times-wrong", 2, 1, 5),
        word("most-wrong", 5, 3, 1),
        word("high-rate", 3, 2, 2),  # 틀린 횟수 2, 오답률 67%
        word("low-rate", 10, 2, 3),  # 틀린 횟수 2, 오답률 20%
        word("tie-old", 4, 1, 4),  # 틀린 횟수 1, 오답률 25%
        word("tie-new", 4, 1, 9),  # 틀린 횟수 1, 오답률 25%, 더 최근에 틀림
    ]
    assert [w.headword for w in rank_wrong_words(stats, 10)] == [
        "most-wrong", "high-rate", "low-rate", "few-times-wrong", "tie-new", "tie-old",
    ]


def test_wrong_words_rate_and_limit():
    ranked = rank_wrong_words([word("a", 3, 2, 3), word("b", 4, 1, 2), word("c", 2, 1, 1)], 2)
    # b 와 c 는 틀린 횟수가 1 로 같고, 오답률이 높은 c(50%)가 b(25%)보다 앞이다. limit 2 라서 b 는 잘린다
    assert [(w.headword, w.attempts, w.wrong_count, w.wrong_rate) for w in ranked] == [("a", 3, 2, 67), ("c", 2, 1, 50)]


def test_wrong_words_same_headword_from_different_sources_are_separate():
    ranked = rank_wrong_words([
        word("apple", 2, 1, 1, source="word", ref_id=1), word("apple", 2, 2, 2, source="my_word", ref_id=1),
    ], 10)
    assert [(w.source, w.wrong_count) for w in ranked] == [("my_word", 2), ("word", 1)]


def test_wrong_words_empty_and_zero_limit():
    assert rank_wrong_words([], 10) == []
    assert rank_wrong_words([word("a", 1, 1)], 0) == []
