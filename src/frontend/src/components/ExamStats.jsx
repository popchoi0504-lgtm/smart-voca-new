// 2026-12-02 - smart-voca - 시험 통계 카드: 성적 추이 막대그래프(회차별/날짜별)와 자주 틀리는 단어 (이슈 #26, VOCA-FR-032·033)
// 파일 위치: src/frontend/src/components/ExamStats.jsx
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { getExamTrend, getWrongWords } from '../api/progress'

/** "2026-12-02" → "12/2" */
function shortDate(isoDate) {
  const [, month, day] = isoDate.split('-')
  return `${Number(month)}/${Number(day)}`
}

/** 막대 하나. 색만으로 알 수 없도록 정답률(%)과 정답/문제 수를 글자로 함께 적는다. */
function Bar({ label, accuracy, correct, total, extra }) {
  return (
    <li className="exam-bar" title={`${label}: ${correct}/${total} 정답 (${accuracy}%)${extra ?? ''}`}>
      <span className="exam-bar-value">{accuracy}%</span>
      <span className="exam-bar-track" aria-hidden="true">
        <span className="exam-bar-fill" style={{ height: `${accuracy}%` }} />
      </span>
      <span className="exam-bar-label">{label}</span>
      <span className="exam-bar-count">{correct}/{total}</span>
    </li>
  )
}

export default function ExamStats() {
  const [trend, setTrend] = useState(null)
  const [wrongWords, setWrongWords] = useState(null)
  const [mode, setMode] = useState('rounds') // rounds(회차별) | daily(날짜별)
  const [errorMessage, setErrorMessage] = useState('')
  const [showAllWrong, setShowAllWrong] = useState(false) // 자주 틀리는 단어는 처음엔 3개만

  useEffect(() => {
    getExamTrend().then(setTrend).catch((error) => setErrorMessage(error.message))
    getWrongWords(10).then(setWrongWords).catch((error) => setErrorMessage(error.message))
  }, [])

  if (errorMessage) return <p className="form-error" role="alert">{errorMessage}</p>
  if (trend === null || wrongWords === null) return <p className="hint-text">불러오는 중…</p>

  return (
    <>
      <section className="card" aria-label="시험 성적 추이">
        <h2 className="section-title">시험 성적 추이</h2>
        {trend.total_exam_count === 0 ? (
          <p className="hint-text">아직 본 시험이 없어요. <Link to="/exam">시험 보러 가기 →</Link></p>
        ) : (
          <>
            <div className="exam-tabs" role="tablist" aria-label="추이 보기 방식">
              <button type="button" role="tab" aria-selected={mode === 'rounds'} onClick={() => setMode('rounds')}>회차별</button>
              <button type="button" role="tab" aria-selected={mode === 'daily'} onClick={() => setMode('daily')}>날짜별</button>
            </div>
            <div className="exam-chart-scroll">
              <ul className="exam-chart" aria-label={mode === 'rounds' ? '회차별 정답률' : '날짜별 정답률'}>
                {mode === 'rounds'
                  ? trend.rounds.map((item) => (
                    <Bar key={item.exam_id} label={`${item.round}회`} accuracy={item.accuracy}
                      correct={item.correct_count} total={item.question_count} extra={` · ${shortDate(item.exam_date)}`} />
                  ))
                  : trend.daily.map((item) => (
                    <Bar key={item.date} label={shortDate(item.date)} accuracy={item.accuracy}
                      correct={item.correct_count} total={item.question_count} extra={` · 시험 ${item.exam_count}회`} />
                  ))}
              </ul>
            </div>
            <p className="hint-text">
              {mode === 'rounds'
                ? `내 시험 ${trend.total_exam_count}회 중 최근 ${trend.rounds.length}회의 정답률이에요.`
                : '그날 본 시험의 정답 수 합 ÷ 문제 수 합이에요. 최근 90일까지 보여요.'}
            </p>
          </>
        )}
      </section>

      <section className="card" aria-label="자주 틀리는 단어">
        <h2 className="section-title">자주 틀리는 단어</h2>
        {wrongWords.items.length === 0 ? (
          <p className="hint-text">아직 시험에서 틀린 단어가 없어요.</p>
        ) : (
          <ol className="exam-wrong-list">
            {(showAllWrong ? wrongWords.items : wrongWords.items.slice(0, 3)).map((item) => (
              <li key={`${item.source}-${item.word_ref_id}`} className="exam-wrong-item">
                <div>
                  <strong>{item.headword}</strong>
                  <p className="hint-text">{item.meaning_ko}</p>
                </div>
                <span className="exam-wrong-count">{item.attempts}번 중 {item.wrong_count}번 틀림 ({item.wrong_rate}%)</span>
              </li>
            ))}
          </ol>
        )}
        {wrongWords.items.length > 3 && (
          <button className="btn btn-block" type="button" aria-expanded={showAllWrong} onClick={() => setShowAllWrong(!showAllWrong)}>
            {showAllWrong ? '접기' : `더 보기 (${wrongWords.items.length - 3}개)`}
          </button>
        )}
      </section>
    </>
  )
}
