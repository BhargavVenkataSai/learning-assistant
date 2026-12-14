import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ChevronDown, LogOut } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { profileService } from '../services/profileService';
import { ThemeToggle } from './ThemeToggle';

export function StudyProfile({ current, loading, error }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [summary, setSummary] = useState('');
  const [summaryError, setSummaryError] = useState('');
  const [generating, setGenerating] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const name = [user?.first_name, user?.last_name].filter(Boolean).join(' ') || user?.username || 'Learner';
  const initials = name.split(/\s+/).slice(0, 2).map(word => word[0]).join('').toUpperCase();
  const resumeRoute = current && `/sessions/${current.session_id}/${current.module_title ? 'learn?activity=lesson' : 'review'}`;

  async function generateSummary() {
    setGenerating(true);
    setSummaryError('');
    try {
      const data = await profileService.generateStudySummary();
      setSummary(data.summary || data.detail);
    } catch (err) {
      setSummaryError(err.response?.status === 429
        ? 'Please wait a minute before requesting another summary.'
        : 'Could not generate your summary. Try again.');
    } finally {
      setGenerating(false);
    }
  }

  async function signOut() {
    setSigningOut(true);
    await logout();
    navigate('/login', { replace: true });
  }

  return (
    <aside className="study-profile" aria-labelledby="study-profile-heading">
      <div className="study-profile-identity">
        <span className="study-avatar" aria-hidden="true">{initials}</span>
        <div>
          <h2 id="study-profile-heading">{name}</h2>
          {user?.username && <p>@{user.username}</p>}
        </div>
      </div>
      <Link to="/profile" className="ui-button ui-secondary">Edit profile</Link>

      <section className="study-profile-block" aria-labelledby="study-progress-heading">
        <h3 id="study-progress-heading">Learning progress</h3>
        {loading ? <p role="status">Loading progress…</p> : error ? <p>{error}</p> : current ? (
          <>
            <p>{current.topic}</p>
            <Link className="study-text-link" to={resumeRoute}>
              {current.lesson_title || current.module_title || 'Review this session'} →
            </Link>
            <progress value={current.completed_modules} max={current.total_modules} aria-label={`Module progress for ${current.topic}`} />
            <p>{current.completed_modules} of {current.total_modules} modules complete</p>
          </>
        ) : <p>Your current lesson will appear once you start a study plan.</p>}
      </section>

      <section className="study-profile-block" aria-labelledby="study-summary-heading">
        <h3 id="study-summary-heading">AI study summary</h3>
        <div aria-live="polite">
          {summary && <p>{summary}</p>}
          {summaryError && <p>{summaryError}</p>}
        </div>
        {!summary && !summaryError && <p>See where you started and what you’ve completed so far.</p>}
        <button type="button" className="ui-button ui-secondary" onClick={generateSummary} disabled={generating}>
          {generating ? 'Writing summary…' : summary ? 'Refresh summary' : 'Generate summary'}
        </button>
      </section>

      <details className="study-profile-block study-settings">
        <summary>Settings <ChevronDown size={16} aria-hidden="true" /></summary>
        <p>Appearance</p>
        <ThemeToggle />
      </details>
      <button type="button" className="ui-button ui-quiet study-logout" onClick={signOut} disabled={signingOut}>
        <LogOut size={16} aria-hidden="true" /> {signingOut ? 'Signing out…' : 'Sign out'}
      </button>
    </aside>
  );
}
