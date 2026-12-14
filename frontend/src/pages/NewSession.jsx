import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { sessionService } from '../services/sessionService';
import { AlertBanner } from '../components/AlertBanner';
import { ArrowRight, ArrowLeft } from 'lucide-react';

export const NewSession = () => {
  const [topic, setTopic] = useState('');
  const [objective, setObjective] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!topic.trim()) {
      setError('Please provide a learning topic to proceed.');
      return;
    }

    try {
      setError('');
      setSubmitting(true);
      const session = await sessionService.createSession(topic.trim(), objective.trim());
      // Navigate directly to the personalized diagnostic survey
      navigate(`/sessions/${session.id}/survey`);
    } catch (err) {
      console.error(err);
      setError(
        err.response?.data?.topic?.[0] ||
        err.response?.data?.detail ||
        'Failed to initialize learning session. Please try again.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  const sampleTopics = [
    { topic: 'Django REST Framework', objective: 'Build scalable APIs with PostgreSQL and JWT authentication' },
    { topic: 'Machine Learning', objective: 'Master supervised algorithms and model evaluation metrics' },
    { topic: 'System Design', objective: 'Prepare for senior engineering architecture interviews' },
    { topic: 'FastAPI & Async Python', objective: 'Build high-performance microservices and background workers' },
  ];

  const handleSelectSample = (sample) => {
    setTopic(sample.topic);
    setObjective(sample.objective);
  };

  return (
    <div className="new-session page-shell">
      <Link className="ui-back inline-flex" to="/dashboard">
        <ArrowLeft size={16} aria-hidden="true" /> Library
      </Link>
      <header className="library-heading">
        <div>
          <h1>New learning session</h1>
          <p>Choose a topic and tell us what you want to achieve.</p>
        </div>
      </header>
      <div className="new-session-grid">
        <form onSubmit={handleSubmit} className="setup-panel">
          <AlertBanner type="error" message={error} onClose={() => setError('')} />
          <label htmlFor="session-topic">Topic</label>
          <input
            id="session-topic"
            type="text"
            required
            maxLength={255}
            value={topic}
            onChange={event => setTopic(event.target.value)}
            placeholder="e.g. Database indexing"
          />
          <label htmlFor="session-goal">Learning goal <span>Optional</span></label>
          <textarea
            id="session-goal"
            rows={4}
            value={objective}
            onChange={event => setObjective(event.target.value)}
            placeholder="e.g. Understand when to use a composite index."
          />
          <div className="setup-actions">
            <button className="ui-button ui-primary" type="submit" disabled={submitting}>
              {submitting ? 'Creating session…' : 'Continue to preferences'}
              <ArrowRight size={17} aria-hidden="true" />
            </button>
          </div>
        </form>

        <section className="setup-panel sample-topics" aria-labelledby="suggested-topics">
          <h2 id="suggested-topics">Example topics</h2>
          {sampleTopics.map(sample => (
            <button
              key={sample.topic}
              type="button"
              aria-pressed={topic === sample.topic && objective === sample.objective}
              onClick={() => handleSelectSample(sample)}
              disabled={submitting}
            >
              <span><strong>{sample.topic}</strong><small>{sample.objective}</small></span>
              <ArrowRight size={15} aria-hidden="true" />
            </button>
          ))}
        </section>
      </div>
    </div>
  );
};
