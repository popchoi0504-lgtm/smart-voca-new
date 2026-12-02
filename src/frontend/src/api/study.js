// 2026-11-04 - smart-voca - 오늘 할 것·새 단어·플래시카드·설정 API 호출 함수 (인터페이스 정의서 4.2·4.3)
// 파일 위치: src/frontend/src/api/study.js
import { apiFetch } from './client'

export function getToday() {
  return apiFetch('/study/today')
}

export async function getNewWords(limit = 10) {
  const data = await apiFetch(`/study/new?limit=${limit}`)
  return data.items
}

/** rating: 'dont_know' | 'unsure' | 'know' */
export function submitFlashcard(wordId, rating) {
  return apiFetch('/study/flashcard', { method: 'POST', body: { word_id: wordId, rating } })
}

/**
 * 오늘의 암기 세션: 새 단어 + 복습 카드가 섞여 있다 (VOCA-FR-011·013).
 * { current_day, total_days, learned_count, total_count, finished, new_count, review_count,
 *   cards: [{ word_id, headword, ..., kind: 'new'|'review_recent'|'review_wrong', day_number }] }
 */
export function getSession() {
  return apiFetch('/study/session')
}

/** 복습 카드 평가. 새 단어는 submitFlashcard, 이미 배운 단어(복습)는 이것을 쓴다. */
export function submitReview(wordId, rating) {
  return apiFetch('/study/review', { method: 'POST', body: { word_id: wordId, rating } })
}

/**
 * 설정을 바꾼다(VOCA-FR-061·062). 바꿀 칸만 보내면 되고, 서버가 돌려준 최신 회원 정보를 반환한다.
 * 칸: daily_new_limit, review_ratio_percent(0~50), exam_question_count(1~50), exam_direction, exam_format
 */
export async function updateSettings(changes) {
  const data = await apiFetch('/me/settings', { method: 'PATCH', body: changes })
  return data.user
}
