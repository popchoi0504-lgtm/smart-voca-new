// 2026-12-02 - smart-voca - 시험 결과 부품: 점수, 틀린 문제와 정답, 맞힌 문제 (이슈 #25, VOCA-FR-025)
// 파일 위치: src/frontend/src/components/ExamResult.jsx

/** 한국 시간으로 보기 좋게 (예: 2026. 12. 2. 오후 3:20) */
export function formatDateTime(isoText) {
  return new Date(isoText).toLocaleString('ko-KR', { dateStyle: 'medium', timeStyle: 'short' })
}

const DIRECTION_LABEL = { en_to_ko: '영어 → 한글', ko_to_en: '한글 → 영어' }
const FORMAT_LABEL = { short: '단답형', choice: '4지선다' }

export default function ExamResult({ result, onRetry, onBack }) {
  const wrongItems = result.items.filter((item) => !item.is_correct)
  const rightItems = result.items.filter((item) => item.is_correct)

  return (
    <>
      <section className="card exam-score" aria-label="시험 점수">
        <p className="exam-score-number">{result.score}<span>점</span></p>
        <p className="exam-score-detail">
          {result.question_count}문제 중 {result.correct_count}문제 정답 · {formatDateTime(result.finished_at)}
        </p>
      </section>

      <section className="card" aria-label="틀린 문제">
        <h2 className="section-title">틀린 문제 {wrongItems.length}개</h2>
        {wrongItems.length === 0 ? (
          <p className="notice">모두 맞혔어요! 👏</p>
        ) : (
          <ul className="exam-review">
            {wrongItems.map((item) => (
              <li key={item.position} className="exam-review-item exam-wrong">
                <p className="exam-review-meta">
                  {item.position}번 · {DIRECTION_LABEL[item.direction]} · {FORMAT_LABEL[item.format]}
                </p>
                <p className="exam-review-prompt">{item.prompt}</p>
                <p>내 답: <strong>{item.user_answer ?? '(답하지 않음)'}</strong></p>
                <p>정답: <strong className="exam-correct-text">{item.correct_answer}</strong></p>
              </li>
            ))}
          </ul>
        )}
      </section>

      {rightItems.length > 0 && (
        <section className="card" aria-label="맞힌 문제">
          <h2 className="section-title">맞힌 문제 {rightItems.length}개</h2>
          <ul className="exam-review">
            {rightItems.map((item) => (
              <li key={item.position} className="exam-review-item">
                <p className="exam-review-prompt">
                  {item.position}번 · {item.prompt} → <strong className="exam-correct-text">{item.correct_answer}</strong>
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="button-row">
        <button className="btn btn-primary" type="button" onClick={onRetry}>다시 시험 보기</button>
        <button className="btn" type="button" onClick={onBack}>지난 시험 목록</button>
      </div>
    </>
  )
}
