import { lazy, Suspense, useLayoutEffect, useRef } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Route, Routes, useLocation, useNavigationType } from 'react-router';
import { Landing } from './Landing';
import { AppShell } from './AppShell';
import { About, Anatomy, Models, NotFound, Research, Workspace } from './Pages';
import './style.css';
import './app.css';
import './neural-rail.css';

const Dashboard = lazy(() => import('./dashboard/Dashboard'));

const pages = [
  { path: '/dashboard', label: 'Command Center', title: 'Research Command Center', Page: Dashboard },
  { path: '/workspace', label: 'Workspace', mobileLabel: 'Workspace', title: 'MRI Analysis', Page: null },
  { path: '/anatomy', label: 'Anatomy Explorer', mobileLabel: 'Anatomy', Page: Anatomy },
  { path: '/models', label: 'Model Intelligence', mobileLabel: 'Models', Page: Models },
  { path: '/research', label: 'Research Lab', Page: Research },
  { path: '/about', label: 'About', title: 'About NeuroVision', Page: About },
];

function NavigationEffects() {
  const { pathname } = useLocation();
  const navigationType = useNavigationType();
  const previous = useRef(pathname);

  useLayoutEffect(() => {
    const path = pathname.replace(/\/+$/, '').toLowerCase() || '/';
    const page = pages.find(page => page.path === path);
    const title = path === '/' ? 'The Neural Observatory' : page?.title ?? page?.label ?? 'Page not found';
    document.title = title + ' | NeuroVision';
    if (previous.current === pathname) return;
    previous.current = pathname;
    document.getElementById(path === '/' ? 'arrival' : 'app-content')?.focus({ preventScroll: true });
    if (navigationType !== 'POP') window.scrollTo(0, 0);
  }, [pathname, navigationType]);
  return null;
}

createRoot(document.getElementById('root')!).render(
  <BrowserRouter>
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route element={<AppShell routes={pages} renderWorkspace={status => <Workspace status={status} />} />}>
        {pages.map(({ path, Page }) => <Route key={path} path={path} element={Page ? <Suspense fallback={<p role="status">Loading page…</p>}><Page /></Suspense> : null} />)}
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
    <NavigationEffects />
  </BrowserRouter>,
);
