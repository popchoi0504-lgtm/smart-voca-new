// 2026-12-09 - smart-voca - 상단 메뉴의 「단어공부」: 마우스를 올리거나 누르면 새 단어·내 단어·즐겨찾기가 펼쳐진다
// 파일 위치: src/frontend/src/components/StudyMenu.jsx
import { useEffect, useRef, useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'

const ITEMS = [
  { to: '/study', label: '새 단어' },
  { to: '/my-words', label: '내 단어' },
  { to: '/favorites', label: '즐겨찾기' },
]

export default function StudyMenu() {
  const { pathname } = useLocation()
  const [isOpen, setIsOpen] = useState(false)
  const box = useRef(null)
  // 세 화면(그 아래 화면 포함) 중 하나에 있으면 「단어공부」를 선택된 모양으로 보여 준다
  const isActive = ITEMS.some((item) => pathname === item.to || pathname.startsWith(`${item.to}/`))

  // 열려 있을 때만: 바깥을 누르거나 Esc 를 누르면 닫는다
  useEffect(() => {
    if (!isOpen) return undefined
    function closeOutside(event) {
      if (!box.current.contains(event.target)) setIsOpen(false)
    }
    function closeOnEscape(event) {
      if (event.key === 'Escape') setIsOpen(false)
    }
    document.addEventListener('pointerdown', closeOutside)
    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.removeEventListener('pointerdown', closeOutside)
      document.removeEventListener('keydown', closeOnEscape)
    }
  }, [isOpen])

  // 마우스는 올리면 열리고 벗어나면 닫힌다. 손가락(터치)은 올리기가 없으므로 아래의 누르기로 열고 닫는다
  function handleHover(event, open) {
    if (event.pointerType === 'mouse') setIsOpen(open)
  }
  function handleClick(event) {
    // 마우스는 올릴 때 이미 열렸으므로 눌러도 닫지 않는다. 터치·키보드는 누를 때마다 열고 닫는다
    setIsOpen(event.nativeEvent.pointerType === 'mouse' ? true : !isOpen)
  }

  return (
    <div className="menu-group" ref={box} onPointerEnter={(event) => handleHover(event, true)}
      onPointerLeave={(event) => handleHover(event, false)}>
      <button className={isActive ? 'menu-toggle on' : 'menu-toggle'} type="button" aria-expanded={isOpen}
        onClick={handleClick}>
        단어공부
      </button>
      {isOpen && (
        <div className="menu-drop">
          {ITEMS.map((item) => (
            <NavLink key={item.to} to={item.to} className={({ isActive: isCurrent }) => (isCurrent ? 'on' : undefined)}
              onClick={() => setIsOpen(false)}>
              {item.label}
            </NavLink>
          ))}
        </div>
      )}
    </div>
  )
}
