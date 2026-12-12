import { Route, Routes } from 'react-router-dom';
import { AppShell } from './components/AppShell';
import { CoursePage } from './pages/CoursePage';
import { DownloadsPage } from './pages/DownloadsPage';
import { LearnPage } from './pages/LearnPage';
import { LibraryPage } from './pages/LibraryPage';
import { SettingsPage } from './pages/SettingsPage';

export function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<LibraryPage />} />
        <Route path="library" element={<LibraryPage />} />
        <Route path="courses/:courseId" element={<CoursePage />} />
        <Route path="courses/:courseId/learn/:lessonId?" element={<LearnPage />} />
        <Route path="downloads" element={<DownloadsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<div className="mx-auto max-w-5xl px-4 py-8 text-sm text-slate-500">Page not found</div>} />
      </Route>
    </Routes>
  );
}
