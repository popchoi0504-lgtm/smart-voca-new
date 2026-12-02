// 2026-12-02 - smart-voca - 시험 API 호출 함수 (이슈 #25, VOCA-FR-021~026)
// 파일 위치: src/frontend/src/api/exams.js
import { apiFetch } from './client'

/**
 * 시험 시작. body: { question_count, direction, format, scope }
 * 응답: { exam_id, requested_count, question_count, notice, items: [{ item_id, position, direction, format, prompt, choices }] }
 * (정답은 들어 있지 않다)
 */
export function startExam(body) {
  return apiFetch('/exams', { method: 'POST', body })
}

/** answers: [{ item_id, answer }]. 응답은 getExam 과 같은 결과 모양 */
export function submitExam(examId, answers) {
  return apiFetch(`/exams/${examId}/submit`, { method: 'POST', body: { answers } })
}

/** { total_count, page, page_size, items: [{ exam_id, exam_date, finished_at, question_count, correct_count, score, ... }] } */
export function getExams(page = 1) {
  return apiFetch(`/exams?page=${page}`)
}

/** { exam_id, question_count, correct_count, score, finished_at, items: [{ position, prompt, choices, user_answer, correct_answer, is_correct, ... }] } */
export function getExam(examId) {
  return apiFetch(`/exams/${examId}`)
}
