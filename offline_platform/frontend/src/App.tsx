import { Route, Routes } from 'react-router-dom';
import { AppShell } from './components/AppShell';
import { LibraryPage } from './pages/LibraryPage';

export function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<LibraryPage />} />
        <Route path="downloads" element={<div className="p-8 text-sm text-slate-500">Downloads</div>} />
        <Route path="settings" element={<div className="p-8 text-sm text-slate-500">Settings</div>} />
        <Route path="*" element={<div className="p-8 text-sm text-slate-500">Page not found</div>} />
      </Route>
    </Routes>
  );
}
