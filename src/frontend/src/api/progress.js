// 2026-11-05 - smart-voca - 학습 기록 요약 API 호출 함수 (인터페이스 정의서 4.5)
// 파일 위치: src/frontend/src/api/progress.js
import { apiFetch } from './client'

/** { today, total_learned_count, total_word_count, current_streak_days, mastery, day: { current_day, total_days, finished } } */
export function getProgressSummary() {
  return apiFetch('/progress/summary')
}

/** { total_count, items: [{ word_id, headword, part_of_speech, meaning_ko, example_en, example_ko, mastery, first_learned_date }] } 최근에 배운 순 */
export function getLearnedWords() {
  return apiFetch('/progress/words')
}

/** { start_date, end_date, days: [{ date, count }], longest_streak_days, studied_days_this_month } 학습한 날만 들어 있다 */
export function getProgressCalendar(days = 84) {
  return apiFetch(`/progress/calendar?days=${days}`)
}

/**
 * 시험 성적 추이 (VOCA-FR-032). 끝난 시험만 계산한다.
 * { total_exam_count, rounds: [{ round, exam_id, exam_date, correct_count, question_count, accuracy }],
 *   daily: [{ date, exam_count, correct_count, question_count, accuracy }] }
 */
export function getExamTrend(rounds = 20, days = 90) {
  return apiFetch(`/progress/exam-trend?rounds=${rounds}&days=${days}`)
}

/** 자주 틀리는 단어 (VOCA-FR-033). { items: [{ source, word_ref_id, headword, meaning_ko, attempts, wrong_count, wrong_rate }] } */
export function getWrongWords(limit = 10) {
  return apiFetch(`/progress/wrong-words?limit=${limit}`)
}
