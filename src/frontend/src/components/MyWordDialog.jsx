// 2026-12-09 - smart-voca - 내 단어 등록·수정 작은 창: 직접 입력과 CSV 가져오기 (VOCA-FR-001~003)
// 파일 위치: src/frontend/src/components/MyWordDialog.jsx
import { useEffect, useRef, useState } from 'react'

import { ApiError } from '../api/client'
import { createMyWord, importMyWordsCsv, updateMyWord } from '../api/myWords'

const MAX_CSV_BYTES = 900_000 // 서버 한도(글자 100만 자)보다 조금 작게: 너무 큰 파일은 올리기 전에 알려 준다

/** 서버 오류를 화면 문구로. CSV 오류는 몇 째 줄이 문제인지도 함께 보여 준다. */
export function messageOf(error) {
  if (error instanceof ApiError && error.fields?.length) {
    return `${error.message} (${error.fields.map((item) => `${item.field}: ${item.message}`).join(' / ')})`
  }
  return error.message
}

/**
 * word 가 없으면 새로 등록(여러 개를 이어서 넣을 수 있게 창을 열어 둔다), 있으면 그 단어를 수정하고 닫는다.
 * onSaved(안내 문구) 는 단어가 바뀔 때마다, onClose 는 창이 닫힐 때 불린다.
 */
export default function MyWordDialog({ word = null, onSaved, onClose }) {
  const [headword, setHeadword] = useState(word?.headword ?? '')
  const [meaning, setMeaning] = useState(word?.meaning_ko ?? '')
  const [message, setMessage] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [isBusy, setIsBusy] = useState(false)
  const dialog = useRef(null)
  const headwordInput = useRef(null)
  const fileInput = useRef(null)

  // showModal(): 뒤 화면을 가리고 Esc 로 닫히는 브라우저 기본 팝업
  useEffect(() => {
    if (!dialog.current.open) dialog.current.showModal()
    headwordInput.current.focus()
  }, [])

  async function handleSubmit(event) {
    event.preventDefault()
    setErrorMessage('')
    setMessage('')
    setIsBusy(true)
    try {
      if (word) {
        await updateMyWord(word.id, headword, meaning)
        onSaved('단어를 수정했어요.')
        onClose()
        return
      }
      await createMyWord(headword, meaning)
      const done = `'${headword.trim()}' 단어를 등록했어요.`
      setMessage(done)
      setHeadword('')
      setMeaning('')
      headwordInput.current.focus()
      onSaved(done)
    } catch (error) {
      setErrorMessage(messageOf(error))
    } finally {
      setIsBusy(false)
    }
  }

  async function handleCsvFile(event) {
    const file = event.target.files?.[0]
    event.target.value = '' // 같은 파일을 다시 골라도 동작하도록 비워 둔다
    if (!file) return
    setErrorMessage('')
    setMessage('')
    if (file.size > MAX_CSV_BYTES) {
      setErrorMessage('파일이 너무 커요. 1MB 이하의 CSV 파일을 골라 주세요.')
      return
    }
    setIsBusy(true)
    try {
      // file.text() 는 UTF-8 로 읽고 맨 앞의 BOM 표시는 자동으로 떼 준다(서버도 한 번 더 확인한다)
      const summary = await importMyWordsCsv(await file.text())
      const done =
        `가져오기 완료: 새 단어 ${summary.inserted}개, 뜻을 덮어쓴 단어 ${summary.updated}개` +
        (summary.duplicate_in_file ? `, 파일 안 중복 ${summary.duplicate_in_file}개(나중 줄 사용)` : '') +
        `. 내 단어는 모두 ${summary.total_count}개예요.`
      setMessage(done)
      onSaved(done)
    } catch (error) {
      setErrorMessage(messageOf(error))
    } finally {
      setIsBusy(false)
    }
  }

  return (
    <dialog ref={dialog} className="word-dialog" aria-labelledby="word-dialog-title" onClose={onClose}>
      <div className="page-head">
        <h2 id="word-dialog-title" className="section-title">{word ? '단어 수정' : '새 단어 등록'}</h2>
        <button className="btn btn-compact" type="button" onClick={onClose}>닫기</button>
      </div>

      <form className="form" onSubmit={handleSubmit}>
        <div className="field">
          <label htmlFor="my-headword">영단어</label>
          <input id="my-headword" ref={headwordInput} value={headword} maxLength={100} autoComplete="off"
            onChange={(event) => setHeadword(event.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="my-meaning">뜻</label>
          <input id="my-meaning" value={meaning} maxLength={200} autoComplete="off"
            onChange={(event) => setMeaning(event.target.value)} />
        </div>
        <button className="btn btn-primary" type="submit" disabled={isBusy}>{word ? '수정 저장' : '등록'}</button>
      </form>

      {message && <p className="notice" role="status">{message}</p>}
      {errorMessage && <p className="form-error" role="alert">{errorMessage}</p>}

      {!word && (
        <section className="word-dialog-csv">
          <p className="field-hint">
            여러 개를 한 번에 넣으려면 첫 줄이 <code>영단어,뜻</code> 인 CSV 파일(UTF-8)을 골라 주세요. 이미 있는
            영단어(대소문자 무시)는 뜻을 덮어쓰고, 파일 안에 같은 단어가 여러 번 있으면 나중 줄을 써요.
          </p>
          <input ref={fileInput} type="file" accept=".csv,text/csv" hidden onChange={handleCsvFile} aria-label="CSV 파일 선택" />
          <button className="btn btn-compact" type="button" disabled={isBusy} onClick={() => fileInput.current?.click()}>
            CSV 파일 고르기
          </button>
        </section>
      )}
    </dialog>
  )
}
