// 2026-12-09 - smart-voca - 설정 자동 저장: 입력칸은 벗어나거나 Enter 를 누를 때, 선택지는 고르자마자 저장한다
// 파일 위치: src/frontend/src/components/AutoSave.jsx
import { useRef, useState } from 'react'

import { fieldErrorsOf } from '../api/client'

const SAVED_VISIBLE_MS = 2500

// 저장 요청은 바꾼 순서대로 하나씩 보낸다(늦게 도착한 옛 응답이 새 값을 덮지 않게)
let queue = Promise.resolve()

/** 칸마다 저장 상태(저장 중·저장함·오류)를 관리한다. */
export function useAutoSave() {
  const [status, setStatus] = useState({}) // { 칸이름: { kind: 'saving' | 'saved' | 'error', text } }
  const timers = useRef({})

  function show(field, kind, text) {
    clearTimeout(timers.current[field])
    setStatus((current) => ({ ...current, [field]: kind ? { kind, text } : undefined }))
  }

  /** 저장에 성공하면 true, 실패하면 false */
  function save(field, action) {
    show(field, 'saving', '저장 중…')
    const request = queue.then(action)
    queue = request.catch(() => {})
    return request.then(
      () => {
        show(field, 'saved', '저장했어요 ✓')
        timers.current[field] = setTimeout(() => show(field), SAVED_VISIBLE_MS)
        return true
      },
      (error) => {
        show(field, 'error', fieldErrorsOf(error)[field] || error.message)
        return false
      },
    )
  }

  return { status, save, fail: (field, text) => show(field, 'error', text), clear: (field) => show(field) }
}

export function SaveStatus({ status }) {
  if (!status) return null
  if (status.kind === 'error') return <p className="field-error" role="alert">{status.text}</p>
  return <p className="status-ok" role="status">{status.text}</p>
}

/**
 * 글자·숫자 입력칸. inputProps 를 입력칸에 그대로 넘긴다.
 * validate(글자) 는 오류 문구를 돌려주고, ignoreEmpty 면 비운 칸은 저장하지 않고 이전 값으로 되돌린다.
 */
export function useAutoField(autoSave, field, initialText, { action, validate, ignoreEmpty = false }) {
  const [text, setText] = useState(initialText)
  const savedText = useRef(initialText) // 마지막으로 저장한 값. 같으면 다시 보내지 않는다

  function commit() {
    if (ignoreEmpty && text.trim() === '') {
      setText(savedText.current ?? '')
      return
    }
    if (text === savedText.current) {
      autoSave.clear(field)
      return
    }
    const message = validate?.(text)
    if (message) {
      autoSave.fail(field, message)
      return
    }
    savedText.current = text
    autoSave.save(field, () => action(text)).then((ok) => {
      if (!ok) savedText.current = null // 실패하면 다음에 다시 저장을 시도한다
    })
  }

  function handleKeyDown(event) {
    // 한글 조합 중의 Enter 는 글자 확정용이므로 무시한다
    if (event.key !== 'Enter' || event.nativeEvent.isComposing) return
    event.preventDefault()
    commit()
  }

  return {
    text,
    inputProps: { value: text, onChange: (event) => setText(event.target.value), onBlur: commit, onKeyDown: handleKeyDown },
  }
}

/** 선택지(색·라디오 버튼). 고르자마자 저장하고, 실패하면 이전 선택으로 되돌린다. */
export function useAutoChoice(autoSave, field, initialValue, action) {
  const [value, setValue] = useState(initialValue)

  function pick(next) {
    if (next === value) return
    const before = value
    setValue(next)
    autoSave.save(field, () => action(next)).then((ok) => {
      if (!ok) setValue((current) => (current === next ? before : current))
    })
  }

  return [value, pick]
}
