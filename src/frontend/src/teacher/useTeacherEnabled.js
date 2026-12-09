// 2026-12-09 - smart-voca - 서버에서 AI 선생님을 켜 두었는지 확인한다(꺼져 있으면 화면에서 숨김)
// 파일 위치: src/frontend/src/teacher/useTeacherEnabled.js
import { useEffect, useState } from 'react'

import { getTeacherStatus } from '../api/ai'

/** 확인이 끝나기 전이나 확인에 실패하면 false (버튼이 잠깐 보였다 사라지지 않게) */
export default function useTeacherEnabled() {
  const [isEnabled, setIsEnabled] = useState(false)
  useEffect(() => {
    getTeacherStatus().then((status) => setIsEnabled(status.enabled)).catch(() => {})
  }, [])
  return isEnabled
}
