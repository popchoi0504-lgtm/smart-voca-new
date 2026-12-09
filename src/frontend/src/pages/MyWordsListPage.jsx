// 2026-11-25 - smart-voca - 내 단어 목록 화면: 검색·수정·삭제 (이슈 #24, VOCA-FR-001~004). 2026-12-09 등록 칸은 작은 창으로 분리
// 파일 위치: src/frontend/src/pages/MyWordsListPage.jsx
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { deleteMyWord, getMyWordProgress, getMyWords } from '../api/myWords'
import MyWordDialog, { messageOf } from '../components/MyWordDialog'

export default function MyWordsListPage() {
  const [result, setResult] = useState(null) // 목록 응답 (null 이면 불러오는 중)
  const [dayProgress, setDayProgress] = useState(null) // 진도 현황 { current_day, total_days, finished } (VOCA-FR-031)
  const [searchText, setSearchText] = useState('') // 입력칸에 쓰는 중인 검색어
  const [query, setQuery] = useState('') // 실제로 검색에 쓰인 검색어
  const [page, setPage] = useState(1)
  const [dialogWord, setDialogWord] = useState(undefined) // undefined: 창 닫힘, null: 새 단어, 객체: 수정
  const [message, setMessage] = useState('') // 성공 안내
  const [errorMessage, setErrorMessage] = useState('')

  // 단어를 등록·삭제·가져오면 전체 개수가 바뀌어 총 일차도 바뀌므로, 개수가 바뀔 때마다 진도를 다시 불러온다
  const totalCount = result?.total_count
  useEffect(() => {
    getMyWordProgress().then(setDayProgress).catch(() => setDayProgress(null))
  }, [totalCount])

  const load = useCallback(() => {
    getMyWords(query, page).then(setResult).catch((error) => setErrorMessage(messageOf(error)))
  }, [query, page])
  useEffect(load, [load])

  async function handleDelete(item) {
    // 실수로 지우지 않도록 한 번 더 확인한다
    if (!window.confirm(`'${item.headword}' 단어를 지울까요? 되돌릴 수 없어요.`)) return
    setErrorMessage('')
    setMessage('')
    try {
      await deleteMyWord(item.id)
      setMessage(`'${item.headword}' 단어를 지웠어요.`)
      // 마지막 쪽의 마지막 단어를 지웠다면 앞 쪽으로 돌아간다
      if (result.items.length === 1 && page > 1) setPage(page - 1)
      else load()
    } catch (error) {
      setErrorMessage(messageOf(error))
    }
  }

  function handleSearch(event) {
    event.preventDefault()
    setPage(1)
    setQuery(searchText.trim())
  }

  function handleSaved(done) {
    setErrorMessage('')
    setMessage(done)
    load()
  }

  const lastPage = result ? Math.max(1, Math.ceil(result.total_count / result.page_size)) : 1

  return (
    <main className="page">
      <div className="page-head">
        <h1 className="page-title">단어 목록</h1>
        <div className="page-head-actions">
          <Link className="btn btn-compact" to="/my-words">공부하기</Link>
          <button className="btn btn-primary btn-compact" type="button" onClick={() => { setMessage(''); setDialogWord(null) }}>
            + 새 단어
          </button>
        </div>
      </div>
      <p className="page-subtitle">
        직접 넣은 단어예요{result ? ` (${query ? '검색 결과' : '전체'} ${result.total_count}개)` : ''}.
        {dayProgress && dayProgress.total_days > 0 && (
          <> 진도: {dayProgress.finished ? '모두 완료' : `${dayProgress.current_day}일차 / 총 ${dayProgress.total_days}일차`}.</>
        )}
      </p>

      {message && <p className="notice" role="status">{message}</p>}
      {errorMessage && <p className="form-error" role="alert">{errorMessage}</p>}

      <form className="my-word-search" role="search" onSubmit={handleSearch}>
        <input id="my-search" type="search" aria-label="영단어 또는 뜻 검색" placeholder="영단어 또는 뜻으로 검색" value={searchText}
          onChange={(event) => setSearchText(event.target.value)} />
        <button className="btn" type="submit">검색</button>
        {query && (
          <button className="btn" type="button" onClick={() => { setSearchText(''); setQuery(''); setPage(1) }}>
            전체 보기
          </button>
        )}
      </form>

      {result === null ? (
        <p>불러오는 중…</p>
      ) : result.items.length === 0 ? (
        <p className="notice">
          {query ? `'${query}' 에 맞는 단어가 없어요.` : '아직 등록한 단어가 없어요. 「+ 새 단어」를 눌러 등록해 보세요.'}
        </p>
      ) : (
        <ul className="learned-list" aria-label="내 단어 목록">
          {result.items.map((item) => (
            <li key={item.id} className="learned-item">
              <div className="learned-head">
                <strong className="learned-word">{item.headword}</strong>
                <span className="word-actions">
                  <button className="btn btn-compact" type="button" onClick={() => { setMessage(''); setDialogWord(item) }}>수정</button>{' '}
                  <button className="btn btn-danger btn-compact" type="button" onClick={() => handleDelete(item)}>삭제</button>
                </span>
              </div>
              <p className="learned-meaning">{item.meaning_ko}</p>
            </li>
          ))}
        </ul>
      )}

      {result && lastPage > 1 && (
        <div className="button-row" aria-label="쪽 이동">
          <button className="btn" type="button" disabled={page <= 1} onClick={() => setPage(page - 1)}>이전</button>
          <span className="page-subtitle">{page} / {lastPage}</span>
          <button className="btn" type="button" disabled={page >= lastPage} onClick={() => setPage(page + 1)}>다음</button>
        </div>
      )}

      {dialogWord !== undefined && (
        <MyWordDialog word={dialogWord} onSaved={handleSaved} onClose={() => setDialogWord(undefined)} />
      )}
    </main>
  )
}
