// 2026-11-25 - smart-voca - 내 단어 공부 화면: 영단어 → 뜻 확인 → 몰랐음/애매함/알았음 (이슈 #24, 복습 일정은 SM-2)
// 파일 위치: src/frontend/src/pages/MyWordsStudyPage.jsx
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { getMyWordSession, reviewMyWord } from '../api/myWords'
import SpeakButton from '../components/SpeakButton'

const RATINGS = [
  { value: 'dont_know', label: '몰랐음' },
  { value: 'unsure', label: '애매함' },
  { value: 'know', label: '알았음' },
]

// 카드 종류별 라벨 (새 단어 / 복습)
const KIND_LABELS = {
  new: '새 단어',
  review_recent: '복습 · 전날 단어',
  review_wrong: '복습 · 자주 몰랐던 단어',
}

export default function MyWordsStudyPage() {
  const [study, setStudy] = useState(null) // 오늘의 세션 { current_day, total_days, finished, cards, ... } (null 이면 불러오는 중)
  const [index, setIndex] = useState(0)
  const [isFlipped, setIsFlipped] = useState(false)
  const [isSending, setIsSending] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  function loadRound() {
    setStudy(null)
    setIndex(0)
    setIsFlipped(false)
    getMyWordSession().then(setStudy).catch((error) => setErrorMessage(error.message))
  }
  useEffect(loadRound, [])

  async function handleRate(rating) {
    setErrorMessage('')
    setIsSending(true)
    try {
      await reviewMyWord(study.cards[index].my_word_id, rating)
      setIsFlipped(false)
      setIndex(index + 1)
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsSending(false)
    }
  }

  if (errorMessage && study === null) {
    return <main className="page"><p className="form-error" role="alert">{errorMessage}</p><Link to="/my-words">내 단어로</Link></main>
  }
  if (study === null) return <main className="page"><p>불러오는 중…</p></main>

  if (study.cards.length === 0) {
    return (
      <main className="page">
        <h1 className="page-title">내 단어 공부</h1>
        <p className="notice">
          {study.finished
            ? '등록한 내 단어를 모두 배웠어요! 🎉'
            : study.total_count === 0
              ? '아직 등록한 내 단어가 없어요. 단어를 먼저 등록해 보세요.'
              : '오늘 목표를 모두 채웠어요. 내일 다시 오세요.'}
        </p>
        <div className="button-row">
          <Link className="btn btn-primary" to="/my-words">내 단어 등록하러 가기</Link>
          <Link className="btn" to="/">홈으로</Link>
        </div>
      </main>
    )
  }

  const newCount = study.cards.filter((card) => card.kind === 'new').length
  const reviewCount = study.cards.length - newCount

  if (index >= study.cards.length) {
    return (
      <main className="page">
        <h1 className="page-title">수고했어요! 🎉</h1>
        <p className="page-subtitle">
          새 단어 {newCount}개{reviewCount > 0 && `와 복습 ${reviewCount}개`}를 공부했어요. 다음 복습 날짜는 단어마다 자동으로 정해졌어요.
        </p>
        <div className="button-row">
          {!study.finished && <button className="btn btn-primary" type="button" onClick={loadRound}>이어서 공부</button>}
          <Link className="btn" to="/my-words">내 단어 목록</Link>
          <Link className="btn" to="/">홈으로</Link>
        </div>
      </main>
    )
  }

  const word = study.cards[index]
  return (
    <main className="page">
      <p className="page-subtitle">
        {study.current_day != null && `${study.current_day}일차 / 총 ${study.total_days}일차 · `}
        {index + 1} / {study.cards.length}
      </p>
      <p className={`card-kind card-kind-${word.kind === 'new' ? 'new' : 'review'}`}>{KIND_LABELS[word.kind]}</p>
      <section className="card flashcard" aria-live="polite">
        <p className="flashcard-word">{word.headword} <SpeakButton text={word.headword} /></p>
        {isFlipped && <p className="flashcard-meaning">{word.meaning_ko}</p>}
      </section>

      {errorMessage && <p className="form-error" role="alert">{errorMessage}</p>}

      {!isFlipped ? (
        <button className="btn btn-primary btn-block" type="button" onClick={() => setIsFlipped(true)}>뜻 보기</button>
      ) : (
        <div className="button-row">
          {RATINGS.map((rating) => (
            <button key={rating.value} className="btn" type="button" disabled={isSending} onClick={() => handleRate(rating.value)}>
              {rating.label}
            </button>
          ))}
        </div>
      )}
    </main>
  )
}
