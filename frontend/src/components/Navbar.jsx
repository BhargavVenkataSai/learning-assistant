import React, { useEffect, useRef } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { ChevronDown, LibraryBig, LogOut, Plus, UserRound } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { ThemeToggle } from './ThemeToggle';

export const Navbar = () => {
  const { user, isAuthenticated, logout } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const accountMenu = useRef(null);

  useEffect(() => {
    if (accountMenu.current) accountMenu.current.open = false;
  }, [pathname]);

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  const libraryActive = pathname === '/dashboard' ||
    (pathname.startsWith('/sessions/') && pathname !== '/sessions/new');
  const initials = (user?.first_name || user?.username || 'L').trim().slice(0, 2).toUpperCase();

  return (
    <>
      <header className="app-header">
        <nav className="app-nav" aria-label="Main navigation">
          <Link className="app-brand" to={isAuthenticated ? '/dashboard' : '/login'}>
            <img className="app-mark" src={`${import.meta.env.BASE_URL}learning-assistant.png?v=2`} width={42} height={42} alt="" />
            <span>Learning Assistant</span>
          </Link>
          {isAuthenticated ? (
            <>
              <Link
                className={`app-nav-library ${libraryActive ? 'is-active' : ''}`}
                to="/dashboard"
                aria-current={pathname === '/dashboard' ? 'page' : undefined}
              >
                <LibraryBig size={16} aria-hidden="true" /> Library
              </Link>
              <div className="app-nav-actions">
                <Link to="/sessions/new" className="ui-button ui-primary nav-new">
                  <Plus size={17} aria-hidden="true" /> New session
                </Link>
                <details
                  className="account-menu"
                  ref={accountMenu}
                  onBlur={(event) => {
                    if (!event.currentTarget.contains(event.relatedTarget)) event.currentTarget.open = false;
                  }}
                  onKeyDown={(event) => {
                    if (event.key === 'Escape' && event.currentTarget.open) {
                      event.currentTarget.open = false;
                      event.currentTarget.querySelector('summary').focus();
                    }
                  }}
                >
                  <summary aria-label="Account and appearance">
                    <span className="account-avatar" aria-hidden="true">{initials}</span>
                    <ChevronDown className="account-chevron" size={14} aria-hidden="true" />
                  </summary>
                  <div className="account-popover">
                    <p className="account-name">{user?.first_name || user?.username}</p>
                    <Link to="/profile" className="account-item" onClick={() => { accountMenu.current.open = false; }}>
                      <UserRound size={16} aria-hidden="true" /> Learner profile
                    </Link>
                    <div className="account-theme">
                      <p>Appearance</p>
                      <ThemeToggle />
                    </div>
                    <button type="button" className="account-item" onClick={handleLogout}>
                      <LogOut size={16} aria-hidden="true" /> Sign out
                    </button>
                  </div>
                </details>
              </div>
            </>
          ) : (
            <div className="app-nav-actions">
              <NavLink className="ui-button ui-quiet" to="/login">Sign in</NavLink>
              <NavLink className="ui-button ui-primary" to="/register">Register</NavLink>
            </div>
          )}
        </nav>
      </header>
      {isAuthenticated && (
        <nav className="mobile-nav" aria-label="Mobile navigation">
          <Link to="/dashboard" className={libraryActive ? 'is-active' : ''} aria-current={pathname === '/dashboard' ? 'page' : undefined}>
            <LibraryBig size={19} aria-hidden="true" /> Library
          </Link>
          <NavLink to="/sessions/new">
            <Plus size={22} aria-hidden="true" /> New session
          </NavLink>
          <NavLink to="/profile">
            <UserRound size={19} aria-hidden="true" /> Profile
          </NavLink>
        </nav>
      )}
    </>
  );
};
