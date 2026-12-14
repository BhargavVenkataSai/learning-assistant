import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, BookOpen, LibraryBig, Plus, Search, Trash2 } from 'lucide-react';
import { sessionService } from '../services/sessionService';
import { LoadingSpinner } from '../components/LoadingSpinner';
import { AlertBanner } from '../components/AlertBanner';
import { StudyProfile } from '../components/StudyProfile';
import { profileService } from '../services/profileService';

const filters = [
  { id: 'all', label: 'All sessions' },
  { id: 'IN_PROGRESS', label: 'In progress' },
  { id: 'SURVEY_PENDING', label: 'Setup needed' },
  { id: 'COMPLETED', label: 'Completed' },
];
const statusLabels = Object.fromEntries(filters.map(({ id, label }) => [id, label]));
const formatDate = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' });

function sessionStatus(session) {
  if (session.status === 'COMPLETED') return 'COMPLETED';
  return session.is_survey_completed ? 'IN_PROGRESS' : 'SURVEY_PENDING';
}

export const Dashboard = () => {
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [error, setError] = useState('');
  const [deletingId, setDeletingId] = useState(null);
  const [filter, setFilter] = useState('all');
  const [query, setQuery] = useState('');
  const [progress, setProgress] = useState({ current: null, loading: true, error: '' });
  const current = progress.current;

  const fetchProgress = useCallback(async () => {
    try {
      const data = await profileService.getStudyProgress();
      setProgress({ current: data.current, loading: false, error: '' });
    } catch {
      setProgress({ current: null, loading: false, error: 'Could not load lesson progress.' });
    }
  }, []);

  const fetchSessions = useCallback(async () => {
    setLoading(true);
    setLoadFailed(false);
    setError('');
    try {
      const entries = [];
      let page = 1;
      let response;
      do {
        response = await sessionService.getSessions(page);
        entries.push(...(response.results || response));
        page += 1;
      } while (response.next);
      setSessions(entries);
    } catch {
      setLoadFailed(true);
      setError('Could not load your sessions.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetchSessions(); }, [fetchSessions]);
  useEffect(() => { fetchProgress(); }, [fetchProgress]);

  const handleDelete = async (session) => {
    if (!window.confirm(`Delete “${session.topic}” and its learning progress?`)) return;
    setDeletingId(session.id);
    setError('');
    try {
      await sessionService.deleteSession(session.id);
      setSessions(current => current.filter(item => item.id !== session.id));
      await fetchProgress();
    } catch {
      setError('Could not delete this session. Try again.');
    } finally {
      setDeletingId(null);
    }
  };

  const normalizedQuery = query.trim().toLowerCase();
  const visibleSessions = sessions.filter(session =>
    (filter === 'all' || sessionStatus(session) === filter) &&
    `${session.topic} ${session.objective || ''}`.toLowerCase().includes(normalizedQuery)
  );
  const unfinished = sessions.find(session => sessionStatus(session) !== 'COMPLETED');
  const nextRoute = current
    ? `/sessions/${current.session_id}/${current.module_title ? 'learn?activity=lesson' : 'review'}`
    : unfinished
      ? `/sessions/${unfinished.id}${sessionStatus(unfinished) === 'SURVEY_PENDING' ? '/survey' : ''}`
      : '/sessions/new';

  return (
    <div className="library-page page-shell">
      <header className="library-heading">
        <div>
          <h1>Your study desk</h1>
        </div>
        <Link className="ui-button ui-primary" to="/sessions/new">
          <Plus size={18} aria-hidden="true" /> New session
        </Link>
      </header>

      <AlertBanner type="error" message={error} onClose={() => setError('')} />

      <div className="study-desk-grid">
        <section className="study-hero" aria-labelledby="study-next-heading">
          <div className="study-hero-copy">
            <p className="study-kicker">Up next{current?.estimated_minutes ? ` · ${current.estimated_minutes} min` : ''}</p>
            <h2 id="study-next-heading">{current?.lesson_title || current?.module_title || current?.topic || unfinished?.topic || 'Choose your next topic'}</h2>
            {current?.module_title && <p>{current.topic} · {current.completed_modules} of {current.total_modules} modules complete</p>}
            <Link className="ui-button study-hero-action" to={nextRoute}>
              {current?.module_title ? 'Continue studying' : current ? 'Review session' : unfinished ? 'Continue setup' : 'Start a session'}
              <ArrowRight size={17} aria-hidden="true" />
            </Link>
          </div>
        </section>
        <StudyProfile {...progress} />
        <div className="study-library">
      {loading ? (
        <div className="ui-empty"><LoadingSpinner size="lg" text="Loading sessions…" /></div>
      ) : loadFailed ? (
        <div className="ui-empty">
          <button className="ui-button ui-secondary" onClick={fetchSessions}>Retry loading</button>
        </div>
      ) : sessions.length === 0 ? (
        <div className="ui-empty">
          <span className="ui-icon"><LibraryBig size={22} aria-hidden="true" /></span>
          <h2>Your library is empty</h2>
          <p>Choose a topic to build your first study plan.</p>
          <Link className="ui-button ui-primary" to="/sessions/new">Start learning <ArrowRight size={16} aria-hidden="true" /></Link>
        </div>
      ) : (
        <>
          <section className="session-library" aria-labelledby="session-list-heading">
            <div className="library-tools">
              <h2 id="session-list-heading">Sessions</h2>
              <label className="library-search">
                <Search size={17} aria-hidden="true" />
                <span className="sr-only">Search sessions</span>
                <input type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="Search sessions" />
              </label>
            </div>
            <div className="library-filters" role="group" aria-label="Filter sessions by status">
              {filters.map(({ id, label }) => (
                <button key={id} type="button" aria-pressed={filter === id} onClick={() => setFilter(id)}>
                  {label}
                </button>
              ))}
            </div>
            <p className="sr-only" role="status">{visibleSessions.length} sessions shown</p>
            {visibleSessions.length ? (
              <ul className="session-list">
                {visibleSessions.map(session => {
                  const status = sessionStatus(session);
                  const route = status === 'SURVEY_PENDING' ? `/sessions/${session.id}/survey` : `/sessions/${session.id}`;
                  return (
                    <li key={session.id}>
                      <Link className="session-entry" to={route}>
                        <span className="ui-icon session-icon"><BookOpen size={17} aria-hidden="true" /></span>
                        <div className="session-name">
                          <span>{session.topic}</span>
                          {session.objective && <small>{session.objective}</small>}
                        </div>
                        <span className={`session-status status-${status.toLowerCase()}`}>{statusLabels[status]}</span>
                        <time dateTime={session.created_at}>{formatDate.format(new Date(session.created_at))}</time>
                        <ArrowRight className="session-arrow" size={17} aria-hidden="true" />
                      </Link>
                      <button
                        type="button"
                        className="delete-session"
                        aria-label={`Delete session ${session.topic}`}
                        title="Delete session"
                        disabled={Boolean(deletingId)}
                        onClick={() => handleDelete(session)}
                      >
                        <Trash2 size={16} aria-hidden="true" />
                      </button>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <div className="ui-empty">
                <h3>No matching sessions</h3>
                <button className="ui-button ui-secondary" onClick={() => { setQuery(''); setFilter('all'); }}>
                  Clear filters
                </button>
              </div>
            )}
          </section>
        </>
      )}
        </div>
        <section className="study-about" aria-labelledby="study-about-heading">
          <p className="study-kicker">About Learning Assistant</p>
          <h2 id="study-about-heading">A study plan for what you want to learn.</h2>
          <p>Set a goal, work through source-backed lessons, and test what you remember. Open citations as you read to see where the material comes from.</p>
        </section>
      </div>
    </div>
  );
};
