// 2026-12-09 - smart-voca - 토스에서 돌아온 주소의 결제 값을 읽는다: '#' 앞(?…)과 뒤(#/…?…) 양쪽을 모두 본다 (FR-SUB-03·06)
// 파일 위치: src/frontend/src/payments/useRedirectParams.js
// 왜 필요한가: 화면 주소가 '#/...' 방식(HashRouter)인데, 토스는 결제 값을 '#' 앞에 붙여서 돌려보낸다.
//             HashRouter 의 useSearchParams 는 '#' 뒤만 읽어서 값이 없다고 판단했다. (가짜 결제는 '#' 뒤에 붙인다)
import { useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'

export function useRedirectParams() {
  const [hashParams] = useSearchParams()
  return useMemo(() => {
    const params = new URLSearchParams(window.location.search)
    for (const [name, value] of hashParams) params.set(name, value) // 같은 이름이면 '#' 뒤의 값이 우선
    return params
  }, [hashParams])
}
