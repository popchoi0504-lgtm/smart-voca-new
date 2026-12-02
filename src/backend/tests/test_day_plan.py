# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - N일차 진도·복습 섞기 순수 계산 테스트 (DB 없음, N일차 진도 설계서 2·3장, 이슈 #27)
# 파일 위치: src/backend/tests/test_day_plan.py
from random import Random

import pytest

from app.core_logic import day_plan as plan


# ---------- 일차 계산 (FR-011) ----------

@pytest.mark.parametrize("position,per_day,expected", [
    (1, 10, 1), (10, 10, 1), (11, 10, 2), (20, 10, 2), (21, 10, 3), (2000, 10, 200), (1, 1, 1), (7, 1, 7), (50, 50, 1), (51, 50, 2),
])
def test_day_of_position(position, per_day, expected):
    assert plan.day_of_position(position, per_day) == expected


@pytest.mark.parametrize("position,per_day", [(0, 10), (-1, 10), (5, 0), (5, -3)])
def test_day_of_position_rejects_bad_values(position, per_day):
    with pytest.raises(ValueError):
        plan.day_of_position(position, per_day)


@pytest.mark.parametrize("total,per_day,expected", [
    (2000, 10, 200), (2000, 30, 67), (250, 10, 25), (25, 10, 3), (10, 10, 1), (1, 50, 1), (0, 10, 0),
])
def test_total_days_rounds_up(total, per_day, expected):
    assert plan.total_days(total, per_day) == expected


def test_total_days_rejects_zero_per_day():
    with pytest.raises(ValueError):
        plan.total_days(100, 0)


# ---------- 진도 현황 (FR-031) ----------

def test_summary_for_new_user_is_day_one():
    summary = plan.summarize([], 100, 10)
    assert (summary.current_day, summary.total_days, summary.learned_count, summary.total_count, summary.finished) == (1, 10, 0, 100, False)


def test_summary_current_day_moves_after_a_full_day():
    assert plan.summarize(range(1, 11), 100, 10).current_day == 2  # 1~10 을 배움 → 2일차
    assert plan.summarize(range(1, 6), 100, 10).current_day == 1  # 1일차를 반만 배움 → 아직 1일차


def test_summary_current_day_is_first_day_with_unlearned_word():
    """중간에 빠진 단어가 있으면 그 일차가 현재 일차다(건너뛰지 않는다)."""
    learned = [*range(1, 5), *range(6, 21)]  # 5번만 안 배움
    assert plan.summarize(learned, 100, 10).current_day == 1


def test_summary_finished_when_everything_learned():
    summary = plan.summarize(range(1, 26), 25, 10)
    assert summary.finished is True and summary.current_day is None and summary.learned_count == 25 and summary.total_days == 3


def test_summary_with_no_words():
    summary = plan.summarize([], 0, 10)
    assert (summary.current_day, summary.total_days, summary.finished) == (None, 0, False)


def test_summary_ignores_out_of_range_and_duplicate_positions():
    summary = plan.summarize([0, 1, 1, 2, 999], 10, 5)
    assert summary.learned_count == 2


def test_changing_per_day_changes_future_days_only_by_calculation():
    learned = range(1, 11)  # 10개 배움
    assert plan.summarize(learned, 100, 10).current_day == 2
    assert plan.summarize(learned, 100, 20).current_day == 1  # 하루 20개로 바꾸면 11번은 아직 1일차에 속한다
    assert plan.summarize(learned, 100, 20).total_days == 5


# ---------- 복습 개수 (FR-013) ----------

@pytest.mark.parametrize("per_day,ratio,available,expected", [
    (10, 0.3, 50, 3), (20, 0.3, 50, 6), (50, 0.3, 100, 15), (1, 0.3, 5, 1), (3, 0.3, 5, 1), (5, 0.3, 5, 2),  # 최소 1, 반올림
    (10, 0.3, 2, 2),  # 후보가 모자라면 있는 만큼
    (10, 0.3, 0, 0), (10, 0.0, 50, 0), (10, -1, 50, 0),
])
def test_review_slots(per_day, ratio, available, expected):
    assert plan.review_slots(per_day, ratio, available) == expected


# ---------- 복습 단어 고르기 ----------

def test_mix_picks_half_recent_and_half_wrong():
    recent, wrong = [f"r{i}" for i in range(10)], [f"w{i}" for i in range(10)]
    chosen = plan.mix_review_words(recent, wrong, 4, Random(1))
    assert len(chosen) == 4
    assert sum(1 for c in chosen if c.startswith("r")) == 2 and [c for c in chosen if c.startswith("w")] == ["w0", "w1"]


def test_mix_odd_slots_gives_recent_one_more():
    chosen = plan.mix_review_words([f"r{i}" for i in range(10)], [f"w{i}" for i in range(10)], 3, Random(1))
    assert sum(1 for c in chosen if c.startswith("r")) == 2 and sum(1 for c in chosen if c.startswith("w")) == 1


def test_mix_fills_from_other_list_when_one_is_short():
    assert len(plan.mix_review_words([], [f"w{i}" for i in range(5)], 3, Random(1))) == 3
    chosen = plan.mix_review_words(["r0"], [], 3, Random(1))
    assert chosen == ["r0"]  # 둘 다 합쳐도 모자라면 있는 만큼
    chosen = plan.mix_review_words([f"r{i}" for i in range(5)], ["w0"], 4, Random(1))
    assert len(chosen) == 4 and "w0" in chosen


def test_mix_never_repeats_same_word_across_lists():
    chosen = plan.mix_review_words(["a", "b", "c"], ["a", "b", "d"], 4, Random(2))
    assert sorted(chosen) == ["a", "b", "c", "d"]


def test_mix_uses_key_to_detect_duplicates():
    recent = [{"id": 1}, {"id": 2}]
    wrong = [{"id": 1}, {"id": 3}]
    chosen = plan.mix_review_words(recent, wrong, 3, Random(1), key=lambda item: item["id"])
    assert sorted(item["id"] for item in chosen) == [1, 2, 3]


def test_mix_zero_slots_and_does_not_change_inputs():
    recent, wrong = ["r0", "r1"], ["w0"]
    assert plan.mix_review_words(recent, wrong, 0, Random(1)) == []
    plan.mix_review_words(recent, wrong, 2, Random(1))
    assert recent == ["r0", "r1"] and wrong == ["w0"]


def test_mix_recent_part_is_random_but_reproducible():
    recent = [f"r{i}" for i in range(20)]
    first = plan.mix_review_words(recent, [], 5, Random(7))
    assert first == plan.mix_review_words(recent, [], 5, Random(7))
    assert first != plan.mix_review_words(recent, [], 5, Random(8))


# ---------- 새 단어와 섞기 ----------

def test_interleave_keeps_all_items_and_each_order():
    new = [f"n{i}" for i in range(7)]
    review = [f"v{i}" for i in range(3)]
    for seed in range(20):
        mixed = plan.interleave(new, review, Random(seed))
        assert len(mixed) == 10
        assert [m for m in mixed if m.startswith("n")] == new  # 새 단어 학습 순서 유지
        assert [m for m in mixed if m.startswith("v")] == review


def test_interleave_does_not_always_put_reviews_at_the_end():
    positions = set()
    for seed in range(30):
        mixed = plan.interleave(["n0", "n1", "n2", "n3"], ["v0"], Random(seed))
        positions.add(mixed.index("v0"))
    assert positions == {0, 1, 2, 3, 4}


def test_interleave_edge_cases():
    assert plan.interleave([], [], Random(1)) == []
    assert plan.interleave(["n0", "n1"], [], Random(1)) == ["n0", "n1"]
    assert plan.interleave([], ["v0", "v1"], Random(1)) == ["v0", "v1"]
