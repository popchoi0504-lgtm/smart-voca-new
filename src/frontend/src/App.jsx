// 2026-11-04 - smart-voca - 화면 경로(주소별로 어떤 화면을 보여줄지) 정의 (VS-1)
// 파일 위치: src/frontend/src/App.jsx
import { Route, Routes } from 'react-router-dom'

import AppShell from './components/AppShell'
import ProtectedRoute from './components/ProtectedRoute'
import { PrivacyPage, TermsPage } from './legal/LegalDocs'
import SourceNotice from './components/SourceNotice'
import ExamPage from './pages/ExamPage'
import FavoritesPage from './pages/FavoritesPage'
import FavoriteStudyPage from './pages/FavoriteStudyPage'
import FlashcardPage from './pages/FlashcardPage'
import HomePage from './pages/HomePage'
import LoginPage from './pages/LoginPage'
import MyWordsPage from './pages/MyWordsPage'
import MyWordsStudyPage from './pages/MyWordsStudyPage'
import NotFoundPage from './pages/NotFoundPage'
import PaymentFailPage from './pages/PaymentFailPage'
import PaymentSuccessPage from './pages/PaymentSuccessPage'
import ProgressPage from './pages/ProgressPage'
import QuizPage from './pages/QuizPage'
import SettingsPage from './pages/SettingsPage'
import SignupPage from './pages/SignupPage'
import SubscribePage from './pages/SubscribePage'
import StatusPage from './pages/StatusPage'

export default function App() {
  return (
    <div className="canvas">
      <Routes>
        {/* 로그인해야 볼 수 있는 화면은 ProtectedRoute 로 감싼다 */}
        <Route path="/" element={<ProtectedRoute><HomePage /></ProtectedRoute>} />
        <Route path="/study" element={<ProtectedRoute><FlashcardPage /></ProtectedRoute>} />
        <Route path="/quiz" element={<ProtectedRoute><QuizPage /></ProtectedRoute>} />
        <Route path="/quiz/check" element={<ProtectedRoute><QuizPage /></ProtectedRoute>} />
        <Route path="/exam" element={<ProtectedRoute><ExamPage /></ProtectedRoute>} />
        <Route path="/favorites" element={<ProtectedRoute><FavoritesPage /></ProtectedRoute>} />
        <Route path="/favorites/study" element={<ProtectedRoute><FavoriteStudyPage /></ProtectedRoute>} />
        <Route path="/my-words" element={<ProtectedRoute><MyWordsPage /></ProtectedRoute>} />
        <Route path="/my-words/study" element={<ProtectedRoute><MyWordsStudyPage /></ProtectedRoute>} />
        <Route path="/progress"element={<ProtectedRoute><ProgressPage /></ProtectedRoute>} />
        <Route path="/settings"element={<ProtectedRoute><SettingsPage /></ProtectedRoute>} />
        <Route path="/subscribe" element={<ProtectedRoute><SubscribePage /></ProtectedRoute>} />
        <Route path="/payment/success" element={<ProtectedRoute><PaymentSuccessPage /></ProtectedRoute>} />
        <Route path="/payment/fail" element={<ProtectedRoute><PaymentFailPage /></ProtectedRoute>} />
        <Route path="/login" element={<AppShell><LoginPage /></AppShell>} />
        <Route path="/signup" element={<AppShell><SignupPage /></AppShell>} />
        <Route path="/terms" element={<AppShell><TermsPage /></AppShell>} />
        <Route path="/privacy" element={<AppShell><PrivacyPage /></AppShell>} />
        <Route path="/status" element={<AppShell><StatusPage /></AppShell>} />
        <Route path="*" element={<AppShell><NotFoundPage /></AppShell>} />
      </Routes>
      {/* 모든 화면 하단에 단어 출처(CC BY-SA 4.0) 표기 */}
      <SourceNotice />
    </div>
  )
}
