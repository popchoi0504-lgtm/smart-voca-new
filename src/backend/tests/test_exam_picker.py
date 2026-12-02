# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 시험 출제·보기·채점 순수 계산 테스트 (DB 없음, 시험 설계서 4·5장, 이슈 #25)
# 파일 위치: src/backend/tests/test_exam_picker.py
from collections import Counter
from random import Random

import pytest

from app.core_logic import exam_picker as picker
from app.core_logic.exam_picker import Candidate, WordHistory


def words(n: int) -> list[Candidate]:
    return [Candidate("my_word", i, f"word{i}", f"뜻{i}") for i in range(1, n + 1)]


# ---------- 가중치 (FR-022) ----------

def test_never_tested_word_has_highest_base_weight():
    assert picker.calculate_weight(WordHistory()) == picker.WEIGHT_BASE + picker.WEIGHT_NEVER_TESTED


def test_just_answered_correctly_has_minimum_weight():
    assert picker.calculate_weight(WordHistory(attempts=3, wrong=0, days_since_last=0)) == picker.WEIGHT_BASE


def test_old_bonus_grows_per_week_and_is_capped():
    one_week = picker.calculate_weight(WordHistory(attempts=1, wrong=0, days_since_last=7))
    long_ago = picker.calculate_weight(WordHistory(attempts=1, wrong=0, days_since_last=700))
    assert one_week == picker.WEIGHT_BASE + 1
    assert long_ago == picker.WEIGHT_BASE + picker.WEIGHT_OLD_MAX


def test_wrong_rate_raises_weight():
    often_wrong = picker.calculate_weight(WordHistory(attempts=4, wrong=4, days_since_last=0))
    half_wrong = picker.calculate_weight(WordHistory(attempts=4, wrong=2, days_since_last=0))
    assert often_wrong == picker.WEIGHT_BASE + picker.WEIGHT_WRONG_RATE
    assert picker.WEIGHT_BASE < half_wrong < often_wrong


# ---------- 단어 뽑기 ----------

def test_pick_returns_requested_count_without_duplicates():
    picked = picker.pick_words(words(20), {}, 8, Random(1))
    assert len(picked) == 8 and len({c.key for c in picked}) == 8


def test_pick_returns_all_when_candidates_are_few():
    assert len(picker.pick_words(words(3), {}, 10, Random(1))) == 3


def test_pick_with_no_candidates_or_zero_count_is_empty():
    assert picker.pick_words([], {}, 5, Random(1)) == []
    assert picker.pick_words(words(5), {}, 0, Random(1)) == []


def test_same_seed_gives_same_result():
    first = picker.pick_words(words(30), {}, 10, Random(42))
    second = picker.pick_words(words(30), {}, 10, Random(42))
    assert first == second


def test_never_tested_and_often_wrong_words_come_up_more_often():
    """같은 후보로 1,000번 뽑아 보면: 본 적 없는 단어 > 자주 틀린 단어 > 방금 맞힌 단어 순으로 많이 나온다."""
    candidates = words(30)
    histories = {c.key: WordHistory(attempts=5, wrong=0, days_since_last=0) for c in candidates}  # 모두 방금 맞힘
    histories[candidates[0].key] = WordHistory()  # word1: 본 적 없음 (가중치 4)
    histories[candidates[1].key] = WordHistory(attempts=5, wrong=5, days_since_last=0)  # word2: 계속 틀림 (가중치 5)
    rng = Random(7)
    counter = Counter()
    for _ in range(1000):
        counter.update(c.ref_id for c in picker.pick_words(candidates, histories, 5, rng))
    normal_average = sum(counter[i] for i in range(3, 31)) / 28
    assert counter[1] > normal_average * 1.5
    assert counter[2] > normal_average * 1.5


# ---------- 방향·형식 (FR-023·024) ----------

@pytest.mark.parametrize("requested", ["en_to_ko", "ko_to_en"])
def test_fixed_direction_is_kept(requested):
    assert {picker.decide_direction(requested, Random(i)) for i in range(20)} == {requested}


def test_mixed_direction_produces_both():
    assert {picker.decide_direction("mixed", Random(i)) for i in range(40)} == {"en_to_ko", "ko_to_en"}


def test_mixed_format_produces_both_and_fixed_is_kept():
    assert {picker.decide_format("mixed", Random(i), True) for i in range(40)} == {"short", "choice"}
    assert {picker.decide_format("choice", Random(i), True) for i in range(10)} == {"choice"}
    assert {picker.decide_format("short", Random(i), True) for i in range(10)} == {"short"}


def test_choice_falls_back_to_short_when_not_possible():
    assert {picker.decide_format("choice", Random(i), False) for i in range(10)} == {"short"}
    assert {picker.decide_format("mixed", Random(i), False) for i in range(20)} == {"short"}


def test_question_and_answer_follow_direction():
    word = Candidate("word", 1, "apple", "사과")
    assert picker.question_and_answer(word, "en_to_ko") == ("apple", "사과")
    assert picker.question_and_answer(word, "ko_to_en") == ("사과", "apple")


# ---------- 4지선다 보기 ----------

def test_build_choices_has_four_unique_options_with_one_correct():
    for seed in range(20):
        options = picker.build_choices("사과", ["배", "귤", "감", "포도", "딸기"], Random(seed))
        assert len(options) == 4 and len(set(options)) == 4 and options.count("사과") == 1


def test_build_choices_skips_answers_equal_to_correct_or_each_other():
    # "Apple" 은 정답과 대소문자만 다르고, "배"는 두 번 나온다 → 쓸 수 있는 오답은 배·귤·감 3개뿐
    options = picker.build_choices("apple", ["Apple", "배", "배", "귤", "감"], Random(1))
    assert sorted(options) == sorted(["apple", "배", "귤", "감"])


def test_build_choices_returns_none_when_not_enough_distractors():
    assert picker.build_choices("사과", ["배", "귤"], Random(1)) is None
    assert picker.build_choices("사과", ["사과", "배", "귤"], Random(1)) is None
    assert picker.build_choices("사과", [], Random(1)) is None


def test_build_choices_order_is_shuffled():
    positions = {picker.build_choices("사과", ["배", "귤", "감"], Random(i)).index("사과") for i in range(40)}
    assert positions == {0, 1, 2, 3}


# ---------- 채점 (FR-025) ----------

def test_split_meaning():
    assert picker.split_meaning("가다, 떠나다") == ["가다", "떠나다"]
    assert picker.split_meaning("가다;떠나다 / 출발하다") == ["가다", "떠나다", "출발하다"]
    assert picker.split_meaning(" , ;") == []


@pytest.mark.parametrize("answer", ["apple", "  Apple ", "APPLE"])
def test_ko_to_en_short_ignores_case_and_outer_spaces(answer):
    assert picker.grade("short", "ko_to_en", answer, "apple") is True


def test_ko_to_en_short_wrong_and_phrase_spacing():
    assert picker.grade("short", "ko_to_en", "apples", "apple") is False
    assert picker.grade("short", "ko_to_en", "look   up", "look up") is True


def test_en_to_ko_short_accepts_whole_meaning_or_any_part():
    assert picker.grade("short", "en_to_ko", "가다, 떠나다", "가다, 떠나다") is True
    assert picker.grade("short", "en_to_ko", "가다", "가다, 떠나다") is True
    assert picker.grade("short", "en_to_ko", "떠나다", "가다, 떠나다") is True
    assert picker.grade("short", "en_to_ko", "오다", "가다, 떠나다") is False


def test_en_to_ko_short_ignores_spacing():
    assert picker.grade("short", "en_to_ko", "알아 보다", "알아보다") is True


def test_choice_needs_exact_option_text():
    assert picker.grade("choice", "en_to_ko", "가다, 떠나다", "가다, 떠나다") is True
    assert picker.grade("choice", "en_to_ko", "가다", "가다, 떠나다") is False  # 보기는 조각 정답을 인정하지 않는다


@pytest.mark.parametrize("answer", [None, "", "   "])
def test_empty_answer_is_wrong(answer):
    assert picker.grade("short", "ko_to_en", answer, "apple") is False
    assert picker.grade("short", "en_to_ko", answer, "가다") is False
    assert picker.grade("choice", "en_to_ko", answer, "가다") is False


def test_empty_meaning_parts_never_match_blank():
    assert picker.grade("short", "en_to_ko", ",", "가다,,") is False


# ---------- 점수 ----------

@pytest.mark.parametrize("correct,total,expected", [(0, 10, 0), (8, 10, 80), (10, 10, 100), (1, 3, 33), (2, 3, 67), (1, 8, 13), (0, 0, 0)])
def test_calculate_score(correct, total, expected):
    assert picker.calculate_score(correct, total) == expected
