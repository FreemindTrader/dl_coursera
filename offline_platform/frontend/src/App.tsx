import { Route, Routes } from 'react-router-dom';
import { AppShell } from './components/AppShell';
import { CoursePage } from './pages/CoursePage';
import { DownloadsPage } from './pages/DownloadsPage';
import { LearnPage } from './pages/LearnPage';
import { LibraryPage } from './pages/LibraryPage';
import { LoginPage } from './pages/LoginPage';
import { MyCoursesPage } from './pages/MyCoursesPage';
import { ProgramPage } from './pages/ProgramPage';
import { SettingsPage } from './pages/SettingsPage';
import { SlugDownloadPage } from './pages/SlugDownloadPage';

export function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<MyCoursesPage />} />
        <Route path="library" element={<LibraryPage />} />
        <Route path="my-courses" element={<MyCoursesPage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="slug-dl" element={<SlugDownloadPage />} />
        <Route path="programs/:collectionSlug" element={<ProgramPage />} />
        <Route path="courses/:courseId" element={<CoursePage />} />
        <Route path="courses/:courseId/learn/:lessonId?" element={<LearnPage />} />
        <Route path="downloads" element={<DownloadsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<div className="mx-auto max-w-5xl px-4 py-8 text-sm text-slate-500 dark:text-slate-400">Page not found</div>} />
      </Route>
    </Routes>
  );
}
