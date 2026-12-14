import React from 'react';
import { BrowserRouter, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import { Navbar } from './components/Navbar';
import { AppRouter } from './router/AppRouter';

const RouteScroll = () => {
  const { pathname } = useLocation();
  React.useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  return null;
};

const StartupScreen = () => {
  const { loading } = useAuth();

  React.useEffect(() => {
    if (loading) return;
    const screen = document.getElementById('boot-screen');
    if (!screen) return;

    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const firstPaint = performance.getEntriesByName('first-contentful-paint', 'paint')[0];
    const remaining = Math.max(0, 720 - (firstPaint ? performance.now() - firstPaint.startTime : 0));
    const timer = window.setTimeout(() => {
      screen.hidden = true;
      document.getElementById('root')?.removeAttribute('inert');
    }, reducedMotion ? 0 : remaining);
    return () => window.clearTimeout(timer);
  }, [loading]);

  return null;
};

export const App = () => {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <AuthProvider>
          <StartupScreen />
          <div className="app-shell font-sans">
            <a href="#main-content" className="sr-only focus:not-sr-only focus:fixed focus:z-50 focus:bg-white focus:text-black focus:p-3">Skip to content</a>
            <RouteScroll />
            <Navbar />
            <main id="main-content" className="app-main" tabIndex={-1}>
              <AppRouter />
            </main>
          </div>
        </AuthProvider>
      </BrowserRouter>
    </ThemeProvider>
  );
};

export default App;
