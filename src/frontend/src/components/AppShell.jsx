// 2026-11-06 - smart-voca - 모든 화면의 바깥 틀: 연회색 바탕 위 큰 흰 패널, 맨 위 상단 메뉴(로고·알약 메뉴·로그아웃)
// 파일 위치: src/frontend/src/components/AppShell.jsx
import { Fragment } from 'react'
import { Link, NavLink } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext'
import Avatar from './Avatar'
import StudyMenu from './StudyMenu'
import { TeacherProvider } from '../teacher/TeacherContext'
import TeacherWidget from '../teacher/TeacherWidget'

const MENU = [
  { to: '/', label: '홈', end: true },
  { to: '/exam', label: '시험' },
  { to: '/progress', label: '학습 기록' },
  { to: '/subscribe', label: '프리미엄' },
]

export default function AppShell({ children }) {
  const { user, signOut } = useAuth()

  return (
    <TeacherProvider>
      <div className="panel">
      <nav className="topbar" aria-label="주 메뉴">
        <Link className="brand" to="/"><i className="brand-mark" aria-hidden="true" />smart-voca</Link>
        {user && (
          <div className="menu">
            {MENU.map((item) => (
              <Fragment key={item.to}>
                <NavLink to={item.to} end={item.end} className={({ isActive }) => (isActive ? 'on' : undefined)}>
                  {item.label}
                </NavLink>
                {/* 「단어공부」 펼침 메뉴는 홈 바로 다음에 둔다 */}
                {item.to === '/' && <StudyMenu />}
              </Fragment>
            ))}
          </div>
        )}
        {user ? (
          <div className="topbar-right">
            <Link className="me-chip" to="/settings" aria-label="내 프로필 설정">
              <Avatar name={user.display_name} color={user.avatar_color} size="sm" />
              <span>{user.display_name}</span>
            </Link>
            <NavLink className={({ isActive }) => (isActive ? 'gear on' : 'gear')} to="/settings" aria-label="설정" title="설정">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
                strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="12" cy="12" r="3" />
                <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
              </svg>
            </NavLink>
            <button className="pill" type="button" onClick={signOut}>로그아웃</button>
          </div>
        ) : (
          <Link className="pill" to="/login">로그인</Link>
        )}
      </nav>
      {children}
      </div>
      {/* 오른쪽 아래 AI 선생님: 로그인한 화면에만 (FR-AI-01) */}
      {user && <TeacherWidget />}
    </TeacherProvider>
  )
}
