// 2026-12-02 - smart-voca - 시험 화면: 설정 → 풀이 → 결과, 그리고 지난 시험 목록 (이슈 #25, VOCA-FR-021~026)
// 파일 위치: src/frontend/src/pages/ExamPage.jsx
import { useCallback, useEffect, useState } from 'react'

import { getExam, getExams, startExam, submitExam } from '../api/exams'
import ExamResult, { formatDateTime } from '../components/ExamResult'

const DIRECTIONS = [
  { value: 'mixed', label: '섞어서' },
  { value: 'en_to_ko', label: '영어 → 한글' },
  { value: 'ko_to_en', label: '한글 → 영어' },
]
const FORMATS = [
  { value: 'mixed', label: '섞어서' },
  { value: 'short', label: '단답형' },
  { value: 'choice', label: '4지선다' },
]
const SCOPES = [
  { value: 'all', label: '내 단어 + 공부한 단어' },
  { value: 'my', label: '내 단어만' },
  { value: 'learned', label: '공부한 단어만' },
]

/** 라디오 버튼 묶음: 한 가지만 고르는 선택지 */
function OptionGroup({ legend, name, options, value, onChange }) {
  return (
    <fieldset className="exam-options">
      <legend>{legend}</legend>
      {options.map((option) => (
        <label key={option.value} className="exam-option">
          <input type="radio" name={name} value={option.value} checked={value === option.value}
            onChange={() => onChange(option.value)} />
          <span>{option.label}</span>
        </label>
      ))}
    </fieldset>
  )
}

export default function ExamPage() {
  const [stage, setStage] = useState('setup') // setup | taking | result
  const [options, setOptions] = useState({ question_count: 10, direction: 'mixed', format: 'mixed', scope: 'all' })
  const [countText, setCountText] = useState('10')
  const [exam, setExam] = useState(null) // 풀고 있는 시험 (startExam 응답)
  const [current, setCurrent] = useState(0) // 지금 보는 문제의 순서(0부터)
  const [answers, setAnswers] = useState({}) // { item_id: 답 }
  const [result, setResult] = useState(null)
  const [history, setHistory] = useState(null) // 지난 시험 목록 응답
  const [historyPage, setHistoryPage] = useState(1)
  const [errorMessage, setErrorMessage] = useState('')
  const [isBusy, setIsBusy] = useState(false)

  const loadHistory = useCallback(() => {
    getExams(historyPage).then(setHistory).catch((error) => setErrorMessage(error.message))
  }, [historyPage])
  useEffect(() => { if (stage === 'setup') loadHistory() }, [stage, loadHistory])

  async function handleStart(event) {
    event.preventDefault()
    setErrorMessage('')
    const count = Number(countText)
    if (!Number.isInteger(count) || count < 1 || count > 50) {
      setErrorMessage('문제 수는 1에서 50 사이의 숫자로 입력해 주세요.')
      return
    }
    setIsBusy(true)
    try {
      setExam(await startExam({ ...options, question_count: count }))
      setAnswers({})
      setCurrent(0)
      setStage('taking')
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsBusy(false)
    }
  }

  async function handleSubmit() {
    setErrorMessage('')
    setIsBusy(true)
    try {
      const payload = exam.items.map((item) => ({ item_id: item.item_id, answer: answers[item.item_id] ?? null }))
      setResult(await submitExam(exam.exam_id, payload))
      setStage('result')
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsBusy(false)
    }
  }

  async function openPastExam(examId) {
    setErrorMessage('')
    try {
      setResult(await getExam(examId))
      setStage('result')
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  function goSetup() {
    setStage('setup')
    setExam(null)
    setResult(null)
    setErrorMessage('')
  }

  // ---------- 풀이 ----------
  if (stage === 'taking' && exam) {
    const question = exam.items[current]
    const isLast = current === exam.items.length - 1
    const answered = exam.items.filter((item) => (answers[item.item_id] ?? '').trim() !== '').length
    const unanswered = exam.items.length - answered
    const setAnswer = (value) => setAnswers({ ...answers, [question.item_id]: value })

    function handleNext(event) {
      event.preventDefault() // 입력칸에서 Enter 를 눌러도 다음 문제로 간다
      if (!isLast) setCurrent(current + 1)
    }

    return (
      <main className="page">
        <h1 className="page-title">시험 {current + 1} / {exam.items.length}</h1>
        <p className="page-subtitle">답한 문제 {answered}개 · 남은 문제 {unanswered}개</p>
        {exam.notice && <p className="notice" role="status">{exam.notice}</p>}

        <form className="card quiz-card exam-question" onSubmit={handleNext}>
          <p className="field-hint">
            {question.direction === 'en_to_ko' ? '이 영단어의 뜻은?' : '이 뜻에 맞는 영단어는?'}
          </p>
          <p className="flashcard-word">{question.prompt}</p>
          {question.format === 'choice' ? (
            <div className="exam-choices" role="radiogroup" aria-label="보기">
              {question.choices.map((choice) => (
                <label key={choice} className={`exam-choice${answers[question.item_id] === choice ? ' is-selected' : ''}`}>
                  <input type="radio" name={`q-${question.item_id}`} checked={answers[question.item_id] === choice}
                    onChange={() => setAnswer(choice)} />
                  <span>{choice}</span>
                </label>
              ))}
            </div>
          ) : (
            <div className="field">
              <label htmlFor="exam-answer">정답 입력</label>
              <input id="exam-answer" value={answers[question.item_id] ?? ''} maxLength={200} autoComplete="off"
                autoFocus onChange={(event) => setAnswer(event.target.value)} />
            </div>
          )}
        </form>

        {errorMessage && <p className="form-error" role="alert">{errorMessage}</p>}
        {isLast && unanswered > 0 && (
          <p className="notice" role="status">아직 답하지 않은 문제가 {unanswered}개 있어요. 그대로 제출하면 오답이 돼요.</p>
        )}
        <div className="button-row">
          <button className="btn" type="button" disabled={current === 0} onClick={() => setCurrent(current - 1)}>이전</button>
          {isLast ? (
            <button className="btn btn-primary" type="button" disabled={isBusy} onClick={handleSubmit}>제출하고 채점하기</button>
          ) : (
            <button className="btn btn-primary" type="button" onClick={() => setCurrent(current + 1)}>다음</button>
          )}
        </div>
        <div className="button-row">
          <button className="btn" type="button" onClick={goSetup}>시험 그만두기</button>
        </div>
      </main>
    )
  }

  // ---------- 결과 ----------
  if (stage === 'result' && result) {
    return (
      <main className="page">
        <h1 className="page-title">시험 결과</h1>
        <ExamResult result={result} onRetry={goSetup} onBack={goSetup} />
      </main>
    )
  }

  // ---------- 설정 + 지난 시험 ----------
  const lastPage = history ? Math.max(1, Math.ceil(history.total_count / history.page_size)) : 1
  return (
    <main className="page">
      <h1 className="page-title">시험</h1>
      <p className="page-subtitle">문제 수와 방식을 고르고 시작해 보세요. 시험 결과는 복습 일정에 영향을 주지 않아요.</p>

      <form className="card" onSubmit={handleStart}>
        <div className="field">
          <label htmlFor="exam-count">문제 수 (1~50)</label>
          <input id="exam-count" type="number" min="1" max="50" value={countText}
            onChange={(event) => setCountText(event.target.value)} />
        </div>
        <OptionGroup legend="출제 방향" name="direction" options={DIRECTIONS} value={options.direction}
          onChange={(value) => setOptions({ ...options, direction: value })} />
        <OptionGroup legend="문제 형식" name="format" options={FORMATS} value={options.format}
          onChange={(value) => setOptions({ ...options, format: value })} />
        <OptionGroup legend="시험 범위" name="scope" options={SCOPES} value={options.scope}
          onChange={(value) => setOptions({ ...options, scope: value })} />
        {errorMessage && <p className="form-error" role="alert">{errorMessage}</p>}
        <button className="btn btn-primary btn-block" type="submit" disabled={isBusy}>시험 시작</button>
      </form>

      <section className="card" aria-label="지난 시험">
        <h2 className="section-title">지난 시험</h2>
        {history === null ? (
          <p>불러오는 중…</p>
        ) : history.items.length === 0 ? (
          <p className="hint-text">아직 본 시험이 없어요.</p>
        ) : (
          <ul className="exam-history">
            {history.items.map((item) => (
              <li key={item.exam_id} className="exam-history-item">
                <div>
                  <strong>{item.score}점</strong>
                  <span className="hint-text"> · {item.correct_count}/{item.question_count} 정답</span>
                  <p className="hint-text">{formatDateTime(item.finished_at)}</p>
                </div>
                <button className="btn" type="button" onClick={() => openPastExam(item.exam_id)}>결과 보기</button>
              </li>
            ))}
          </ul>
        )}
        {history && lastPage > 1 && (
          <div className="button-row" aria-label="쪽 이동">
            <button className="btn" type="button" disabled={historyPage <= 1} onClick={() => setHistoryPage(historyPage - 1)}>이전</button>
            <span className="page-subtitle">{historyPage} / {lastPage}</span>
            <button className="btn" type="button" disabled={historyPage >= lastPage} onClick={() => setHistoryPage(historyPage + 1)}>다음</button>
          </div>
        )}
      </section>
    </main>
  )
}
