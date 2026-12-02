# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - N일차 진도 계산, 복습 개수·복습 단어 고르기·새 단어와 섞기 (순수 함수: DB·화면을 모른다)
# 파일 위치: src/backend/app/core_logic/day_plan.py (N일차 진도 설계서 2·3장, 이슈 #27, VOCA-FR-011·013)
import math
from collections.abc import Callable, Hashable, Iterable
from dataclasses import dataclass
from random import Random
from typing import TypeVar

REVIEW_RATIO = 0.3  # 복습 비율 기본값(30%). 실제 값은 회원 설정(users.review_ratio_percent)이 정하고, 이 상수는 기본값의 기준으로만 남겨 둔다

T = TypeVar("T")


def day_of_position(position: int, per_day: int) -> int:
    """단어 순서(1부터)가 몇 일차인지. 하루 per_day 개씩 자른다: per_day 가 10 이면 1~10번 → 1일차, 11번 → 2일차."""
    if position < 1 or per_day < 1:
        raise ValueError("순서와 하루 학습량은 1 이상이어야 합니다.")
    return (position - 1) // per_day + 1


def total_days(total_count: int, per_day: int) -> int:
    """전체 일차 수(올림). 단어가 없으면 0."""
    if per_day < 1:
        raise ValueError("하루 학습량은 1 이상이어야 합니다.")
    return math.ceil(total_count / per_day) if total_count > 0 else 0


@dataclass(frozen=True)
class DaySummary:
    current_day: int | None  # 아직 안 배운 단어가 있는 가장 앞 일차. 전부 배웠거나 단어가 없으면 None
    total_days: int
    learned_count: int
    total_count: int
    finished: bool  # 단어가 있고 전부 배웠는가


def summarize(learned_positions: Iterable[int], total_count: int, per_day: int) -> DaySummary:
    """진도 현황. learned_positions 는 배운 단어의 순서(1부터)들. 범위(1~total_count) 밖 값은 무시한다."""
    learned = {p for p in learned_positions if 1 <= p <= total_count}
    first_unlearned = next((p for p in range(1, total_count + 1) if p not in learned), None)
    return DaySummary(
        current_day=None if first_unlearned is None else day_of_position(first_unlearned, per_day),
        total_days=total_days(total_count, per_day),
        learned_count=len(learned),
        total_count=total_count,
        finished=total_count > 0 and first_unlearned is None,
    )


def review_slots(per_day: int, ratio: float, available: int) -> int:
    """오늘 섞을 복습 단어 수 = 하루 학습량 × 복습 비율(반올림), 최소 1. 복습할 단어가 없거나 비율이 0 이면 0."""
    if available <= 0 or ratio <= 0:
        return 0
    return min(available, max(1, int(per_day * ratio + 0.5)))


def mix_review_words(
    recent: list[T], frequently_wrong: list[T], slots: int, rng: Random, key: Callable[[T], Hashable] = lambda item: item
) -> list[T]:
    """복습 단어를 고른다: 전날 외운 단어(recent)와 자주 틀린 단어(frequently_wrong)를 반반씩.

    - recent 는 무작위로 일부만, frequently_wrong 은 넘겨받은 순서(많이 틀린 순)대로 앞에서부터 고른다.
    - 칸이 홀수면 전날 단어가 하나 더 많다. 한쪽이 모자라면 다른 쪽으로 채운다.
    - 같은 단어(key 가 같은 것)는 한 번만 넣는다.
    """
    if slots <= 0:
        return []
    wrong_target = slots // 2
    recent_target = slots - wrong_target
    chosen: list[T] = []
    seen: set[Hashable] = set()

    def take(candidates: list[T], target: int) -> None:
        for item in candidates:
            if len(chosen) >= slots or target <= 0:
                return
            if key(item) in seen:
                continue
            seen.add(key(item))
            chosen.append(item)
            target -= 1

    shuffled_recent = rng.sample(recent, len(recent))  # 원본은 바꾸지 않는다
    take(shuffled_recent, recent_target)
    take(frequently_wrong, wrong_target)
    take(frequently_wrong, slots)  # 남은 칸은 두 목록의 남은 단어로 채운다(자주 틀린 단어 먼저)
    take(shuffled_recent, slots)
    return chosen


def interleave(new_items: list[T], review_items: list[T], rng: Random) -> list[T]:
    """새 단어 사이사이에 복습 단어를 무작위 자리에 끼워 넣는다. 새 단어끼리의 순서(학습 순서)와 복습끼리의 순서는 그대로다."""
    total = len(new_items) + len(review_items)
    review_positions = set(rng.sample(range(total), len(review_items)))
    new_iter, review_iter = iter(new_items), iter(review_items)
    return [next(review_iter) if index in review_positions else next(new_iter) for index in range(total)]
