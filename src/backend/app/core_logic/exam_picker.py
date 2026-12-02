# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 시험 출제(가중치 무작위 추출)·방향/형식 정하기·4지선다 보기 만들기·채점 (순수 함수: DB·화면을 모른다)
# 파일 위치: src/backend/app/core_logic/exam_picker.py (시험 설계서 4·5장, 이슈 #25, VOCA-FR-022~025)
import re
from dataclasses import dataclass
from random import Random

# ---- 가중치 숫자는 여기 한곳에 모았다. 바꾸면 "어떤 단어가 더 잘 나오는지"가 달라진다 ----
WEIGHT_BASE = 1.0  # 모든 단어가 최소한 가지는 기본 가중치
WEIGHT_NEVER_TESTED = 3.0  # 시험 본 적 없는 단어에 더하는 값
WEIGHT_OLD_MAX = 2.0  # "오래된 단어"에 더할 수 있는 최댓값
DAYS_PER_OLD_STEP = 7  # 마지막 출제 후 이만큼(일) 지날 때마다 가중치 1 씩 늘어난다
WEIGHT_WRONG_RATE = 4.0  # 오답률(0~1)에 곱해서 더하는 값

CHOICE_COUNT = 4  # 4지선다
MEANING_SEPARATORS = re.compile(r"[,;/，；]")  # 뜻 하나에 여러 의미가 있을 때 나누는 글자


@dataclass(frozen=True)
class Candidate:
    """출제 후보 단어 한 개. source 는 word(공용)/my_word(내 단어), ref_id 는 그 표의 번호."""

    source: str
    ref_id: int
    headword: str
    meaning_ko: str

    @property
    def key(self) -> tuple[str, int]:
        return (self.source, self.ref_id)


@dataclass(frozen=True)
class WordHistory:
    """끝난 시험에서 이 단어의 기록. attempts 가 0 이면 시험을 본 적 없는 단어."""

    attempts: int = 0
    wrong: int = 0
    days_since_last: int = 0  # 마지막으로 출제된 지 며칠(attempts 가 0 이면 쓰지 않는다)


def calculate_weight(history: WordHistory) -> float:
    """단어 하나의 뽑힐 가중치. 본 적 없음 > 오래됨 > 자주 틀림 순으로 더 잘 뽑히게 한다(FR-022)."""
    if history.attempts <= 0:
        return WEIGHT_BASE + WEIGHT_NEVER_TESTED
    old_bonus = min(max(history.days_since_last, 0) / DAYS_PER_OLD_STEP, WEIGHT_OLD_MAX)
    wrong_rate = min(history.wrong / history.attempts, 1.0)
    return WEIGHT_BASE + old_bonus + WEIGHT_WRONG_RATE * wrong_rate


def pick_words(
    candidates: list[Candidate], histories: dict[tuple[str, int], WordHistory], count: int, rng: Random
) -> list[Candidate]:
    """가중치가 클수록 더 잘 뽑히는 무작위 추출. 같은 단어는 한 번만 뽑는다.

    방법(Efraimidis-Spirakis): 단어마다 `무작위값 ** (1 / 가중치)` 를 매기고 큰 순서로 count 개를 고른다.
    가중치가 클수록 1 에 가까운 값이 나오기 쉬워서 앞에 서는 일이 잦다. 후보가 count 보다 적으면 있는 만큼만 돌려준다.
    """
    scored = []
    for candidate in candidates:
        weight = calculate_weight(histories.get(candidate.key, WordHistory()))
        random_value = 1.0 - rng.random()  # random() 은 0 을 낼 수 있어서 (0, 1] 로 바꾼다
        scored.append((random_value ** (1.0 / weight), candidate))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [candidate for _, candidate in scored[: max(count, 0)]]


def decide_direction(requested: str, rng: Random) -> str:
    """요청이 mixed 면 문항마다 둘 중 하나를 무작위로 정한다(FR-023)."""
    if requested == "mixed":
        return rng.choice(["en_to_ko", "ko_to_en"])
    return requested


def decide_format(requested: str, rng: Random, choice_possible: bool) -> str:
    """요청이 mixed 면 문항마다 무작위. 보기를 만들 단어가 모자라면(choice_possible=False) 단답형으로 바꾼다(FR-024)."""
    chosen = rng.choice(["short", "choice"]) if requested == "mixed" else requested
    if chosen == "choice" and not choice_possible:
        return "short"
    return chosen


def question_and_answer(candidate: Candidate, direction: str) -> tuple[str, str]:
    """(화면에 보여 줄 문제 글자, 정답 글자). 영→한이면 영단어를 보여 주고 뜻이 정답이다."""
    if direction == "en_to_ko":
        return candidate.headword, candidate.meaning_ko
    return candidate.meaning_ko, candidate.headword


def build_choices(correct_answer: str, other_answers: list[str], rng: Random) -> list[str] | None:
    """정답 1 + 오답 3 을 섞은 보기 4개. 정답과 같은 글자·서로 같은 글자는 오답 후보에서 뺀다.

    오답 후보가 3개 미만이면 None(4지선다를 못 만든다).
    """
    correct_key = _normalize_text(correct_answer)
    seen = {correct_key}
    distractors = []
    for answer in other_answers:
        key = _normalize_text(answer)
        if key and key not in seen:
            seen.add(key)
            distractors.append(answer)
    if len(distractors) < CHOICE_COUNT - 1:
        return None
    options = rng.sample(distractors, CHOICE_COUNT - 1) + [correct_answer]
    rng.shuffle(options)
    return options


def _normalize_text(text: str) -> str:
    """대소문자를 무시하고 공백을 한 칸으로 줄인다."""
    return " ".join(text.casefold().split())


def _remove_spaces(text: str) -> str:
    """한국어 뜻 비교용: 띄어쓰기 차이를 무시한다."""
    return "".join(text.casefold().split())


def split_meaning(meaning: str) -> list[str]:
    """뜻 "가다, 떠나다" 를 ["가다", "떠나다"] 로 나눈다. 빈 조각은 버린다."""
    return [part.strip() for part in MEANING_SEPARATORS.split(meaning) if part.strip()]


def grade(format_: str, direction: str, answer: str | None, correct_answer: str) -> bool:
    """채점. 서버에 저장된 정답(correct_answer)과 비교한다(FR-025). 빈 답은 오답.

    - 4지선다: 고른 보기가 정답과 같은 글자(대소문자·공백 무시)면 정답
    - 단답형 한→영: 영단어가 같으면 정답(대소문자·앞뒤 공백 무시)
    - 단답형 영→한: 정답 뜻 전체 또는 뜻 조각 중 하나와 같으면 정답(띄어쓰기 무시)
    """
    if answer is None or not answer.strip():
        return False
    if format_ == "choice" or direction == "ko_to_en":
        return _normalize_text(answer) == _normalize_text(correct_answer)
    typed = _remove_spaces(answer)
    accepted = [correct_answer, *split_meaning(correct_answer)]
    return any(typed == _remove_spaces(candidate) for candidate in accepted)


def calculate_score(correct_count: int, question_count: int) -> int:
    """정답 수 ÷ 문제 수 × 100 을 반올림(0.5 는 올림). 문제가 0개면 0점."""
    if question_count <= 0:
        return 0
    return int(correct_count * 100 / question_count + 0.5)
