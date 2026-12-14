import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { sessionService } from '../services/sessionService';
import { LoadingSpinner } from '../components/LoadingSpinner';
import { AlertBanner } from '../components/AlertBanner';
import { CheckCircle, Star, ArrowLeft, Send, AlertCircle } from 'lucide-react';

// ---------------------------------------------------------------------------
// Star rating component
// ---------------------------------------------------------------------------
const StarRating = ({ value, onChange, label }) => (
  <div>
    {label && <p className="text-sm font-semibold text-gray-900 dark:text-white mb-2">{label}</p>}
    <div className="flex gap-2">
      {[1, 2, 3, 4, 5].map(n => (
        <button
          key={n}
          type="button"
          aria-label={`${n} star${n > 1 ? 's' : ''}`}
          onClick={() => onChange(n)}
          className={`transition-colors p-1 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 ${
            n <= value ? 'text-amber-400 dark:text-amber-400' : 'text-gray-300 dark:text-gray-600 hover:text-amber-300'
          }`}
        >
          <Star className="w-7 h-7" fill={n <= value ? 'currentColor' : 'none'} />
        </button>
      ))}
    </div>
  </div>
);

// ---------------------------------------------------------------------------
// Checkbox toggle
// ---------------------------------------------------------------------------
const CheckOption = ({ label, checked, onChange }) => (
  <label className={`flex items-center gap-3 p-3.5 rounded-xl border cursor-pointer transition-colors select-none ${
    checked
      ? 'bg-brand-50 border-brand-300 text-brand-900 dark:bg-brand-950/40 dark:border-brand-600 dark:text-brand-200'
      : 'bg-white dark:bg-surface-800/80 border-gray-200 dark:border-white/10 hover:bg-gray-50 dark:hover:bg-surface-700/60 text-gray-800 dark:text-gray-200'
  }`}>
    <input
      type="checkbox"
      checked={checked}
      onChange={e => onChange(e.target.checked)}
      className="w-4 h-4 text-brand-600 rounded border-gray-300 dark:border-gray-600 focus:ring-brand-500"
    />
    <span className="text-sm font-medium">{label}</span>
  </label>
);

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------
export const ReviewPage = () => {
  const { id: sessionId } = useParams();
  const navigate = useNavigate();

  const [session, setSession] = useState(null);
  const [existingFeedback, setExistingFeedback] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState('');

  // Form state
  const [rating, setRating] = useState(0);
  const [clarityRating, setClarityRating] = useState(0);
  const [difficultyRating, setDifficultyRating] = useState('JUST_RIGHT');
  const [wantsMoreExamples, setWantsMoreExamples] = useState(false);
  const [wantsMoreDiagrams, setWantsMoreDiagrams] = useState(false);
  const [wantsMorePractical, setWantsMorePractical] = useState(false);
  const [tooMuchTheory, setTooMuchTheory] = useState(false);
  const [wantsSimpler, setWantsSimpler] = useState(false);
  const [freeText, setFreeText] = useState('');

  // -------------------------------------------------------------------------
  // Load session + existing feedback
  // -------------------------------------------------------------------------
  useEffect(() => {
    const load = async () => {
      try {
        const [sessionData, feedbackData] = await Promise.all([
          sessionService.getSession(sessionId),
          sessionService.getFeedback(sessionId).catch(err => {
            if (err.response?.status === 404) return null;
            throw err;
          }),
        ]);
        setSession(sessionData);

        if (feedbackData) {
          // Pre-fill form with existing feedback
          setExistingFeedback(feedbackData);
          setRating(feedbackData.rating || 0);
          setClarityRating(feedbackData.clarity_rating || 0);
          setDifficultyRating(feedbackData.difficulty_rating || 'JUST_RIGHT');
          setWantsMoreExamples(feedbackData.wants_more_examples || false);
          setWantsMoreDiagrams(feedbackData.wants_more_diagrams || false);
          setWantsMorePractical(feedbackData.wants_more_practical || false);
          setTooMuchTheory(feedbackData.too_much_theory || false);
          setWantsSimpler(feedbackData.wants_simpler_explanations || false);
          setFreeText(feedbackData.free_text_feedback || '');
          setSubmitted(true);
        }
      } catch (err) {
        setError('Failed to load session data.');
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [sessionId]);

  // -------------------------------------------------------------------------
  // Submit
  // -------------------------------------------------------------------------
  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (rating === 0) {
      setError('Please provide an overall satisfaction rating.');
      return;
    }
    if (clarityRating === 0) {
      setError('Please rate the clarity of explanations.');
      return;
    }

    const payload = {
      rating,
      clarity_rating: clarityRating,
      difficulty_rating: difficultyRating,
      wants_more_examples: wantsMoreExamples,
      wants_more_diagrams: wantsMoreDiagrams,
      wants_more_practical: wantsMorePractical,
      too_much_theory: tooMuchTheory,
      wants_simpler_explanations: wantsSimpler,
      free_text_feedback: freeText.trim(),
    };

    setSubmitting(true);
    try {
      if (existingFeedback) {
        await sessionService.updateFeedback(sessionId, payload);
      } else {
        await sessionService.submitFeedback(sessionId, payload);
      }
      setSubmitted(true);
      setExistingFeedback(payload);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to submit feedback. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  // -------------------------------------------------------------------------
  // Render
  // -------------------------------------------------------------------------
  if (loading) {
    return (
      <div className="py-24 flex justify-center">
        <LoadingSpinner size="lg" text="Loading review..." />
      </div>
    );
  }

  // Confirmed submission view
  // Confirmed submission view
  if (submitted && existingFeedback) {
    return (
      <div className="max-w-xl mx-auto px-4 py-20 text-center">
        <div className="w-20 h-20 bg-emerald-100 dark:bg-emerald-950/60 rounded-full flex items-center justify-center mx-auto mb-6">
          <CheckCircle className="w-10 h-10 text-emerald-600 dark:text-emerald-400" />
        </div>
        <h2 className="text-2xl font-bold text-gray-900 dark:text-white mb-2">Review Submitted</h2>
        <p className="text-gray-600 dark:text-gray-300 mb-2">
          Thank you for your feedback on <span className="font-semibold text-gray-900 dark:text-white">{session?.topic}</span>.
        </p>
        <p className="text-sm text-gray-500 dark:text-gray-400 mb-8">
          Your responses have been saved and will inform future personalisation.
        </p>
        <div className="flex flex-col sm:flex-row gap-3 justify-center">
          <button
            onClick={() => setSubmitted(false)}
            className="px-5 py-2.5 border border-gray-300 dark:border-white/20 text-gray-700 dark:text-gray-200 font-medium rounded-xl hover:bg-gray-100 dark:hover:bg-white/5 transition-colors text-sm"
          >
            Edit Review
          </button>
          <button
            onClick={() => navigate('/dashboard')}
            className="px-5 py-2.5 bg-brand-600 hover:bg-brand-500 text-white font-medium rounded-xl transition-colors text-sm"
          >
            Back to Dashboard
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto px-4 py-10">
      {/* Back */}
      <button
        onClick={() => navigate(`/sessions/${sessionId}/learn`)}
        className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-900 dark:text-gray-400 dark:hover:text-white mb-8 transition-colors"
      >
        <ArrowLeft className="w-4 h-4" /> Back to Classroom
      </button>

      {/* Header */}
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-1">Learning Review</h1>
        <p className="text-gray-600 dark:text-gray-400 text-sm">
          How was your experience learning{' '}
          <span className="font-semibold text-gray-900 dark:text-white">{session?.topic}</span>?
          Your feedback is stored and will be used to personalise future sessions.
        </p>
      </div>

      {error && (
        <div className="mb-6 p-3 bg-red-50 border border-red-200 dark:bg-red-500/10 dark:border-red-500/30 text-red-800 dark:text-red-300 rounded-xl flex items-start gap-2 text-sm">
          <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-8">

        {/* Overall satisfaction */}
        <section className="p-6 bg-white dark:bg-surface-800 border border-gray-200 dark:border-white/10 rounded-xl shadow-sm">
          <StarRating
            value={rating}
            onChange={setRating}
            label="Overall Satisfaction *"
          />
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-2">1 = Very poor &nbsp;·&nbsp; 5 = Excellent</p>
        </section>

        {/* Clarity */}
        <section className="p-6 bg-white dark:bg-surface-800 border border-gray-200 dark:border-white/10 rounded-xl shadow-sm">
          <StarRating
            value={clarityRating}
            onChange={setClarityRating}
            label="Clarity of Explanations *"
          />
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-2">1 = Very unclear &nbsp;·&nbsp; 5 = Crystal clear</p>
        </section>

        {/* Difficulty */}
        <section className="p-6 bg-white dark:bg-surface-800 border border-gray-200 dark:border-white/10 rounded-xl shadow-sm">
          <p className="text-sm font-semibold text-gray-900 dark:text-white mb-3">Difficulty Level</p>
          <div className="flex flex-wrap gap-3">
            {[
              { value: 'TOO_EASY', label: 'Too Easy' },
              { value: 'JUST_RIGHT', label: 'Just Right' },
              { value: 'TOO_HARD', label: 'Too Hard' },
            ].map(opt => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setDifficultyRating(opt.value)}
                className={`px-5 py-2.5 rounded-xl text-sm font-medium border transition-colors ${
                  difficultyRating === opt.value
                    ? 'bg-brand-600 text-white border-brand-600 shadow-sm'
                    : 'bg-gray-100 dark:bg-surface-700/80 text-gray-800 dark:text-gray-200 border-gray-200 dark:border-white/10 hover:bg-gray-200 dark:hover:bg-surface-600'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </section>

        {/* What would improve learning */}
        <section className="p-6 bg-white dark:bg-surface-800 border border-gray-200 dark:border-white/10 rounded-xl shadow-sm">
          <p className="text-sm font-semibold text-gray-900 dark:text-white mb-3">What would improve your learning?</p>
          <div className="space-y-2.5">
            <CheckOption label="More examples" checked={wantsMoreExamples} onChange={setWantsMoreExamples} />
            <CheckOption label="More diagrams" checked={wantsMoreDiagrams} onChange={setWantsMoreDiagrams} />
            <CheckOption label="More practical exercises" checked={wantsMorePractical} onChange={setWantsMorePractical} />
            <CheckOption label="Less theory" checked={tooMuchTheory} onChange={setTooMuchTheory} />
            <CheckOption label="Simpler explanations" checked={wantsSimpler} onChange={setWantsSimpler} />
          </div>
        </section>

        {/* Free-text */}
        <section className="p-6 bg-white dark:bg-surface-800 border border-gray-200 dark:border-white/10 rounded-xl shadow-sm">
          <label htmlFor="freeText" className="block text-sm font-semibold text-gray-900 dark:text-white mb-2">
            Anything else? <span className="text-gray-500 dark:text-gray-400 font-normal">(optional)</span>
          </label>
          <textarea
            id="freeText"
            value={freeText}
            onChange={e => setFreeText(e.target.value)}
            rows={4}
            maxLength={2000}
            placeholder='e.g. "I need more Python examples and less abstract theory."'
            className="w-full px-4 py-3 text-sm bg-white dark:bg-surface-700/60 border border-gray-300 dark:border-white/10 rounded-xl text-gray-900 dark:text-white placeholder-gray-400 dark:placeholder-gray-500 focus:ring-2 focus:ring-brand-500 focus:border-transparent resize-none transition-shadow"
          />
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-1 text-right">{freeText.length}/2000</p>
        </section>

        {/* Submit */}
        <div className="flex justify-end gap-3">
          <button
            type="button"
            onClick={() => navigate(`/sessions/${sessionId}/learn`)}
            className="px-5 py-2.5 border border-gray-300 dark:border-white/20 text-gray-700 dark:text-gray-200 font-medium rounded-xl hover:bg-gray-100 dark:hover:bg-white/5 transition-colors text-sm"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="flex items-center gap-2 px-6 py-2.5 bg-brand-600 hover:bg-brand-500 disabled:opacity-60 text-white font-semibold rounded-xl transition-colors shadow-sm text-sm"
          >
            {submitting ? (
              <LoadingSpinner size="sm" />
            ) : (
              <Send className="w-4 h-4" />
            )}
            {submitting ? 'Submitting…' : existingFeedback ? 'Update Review' : 'Submit Learning Review'}
          </button>
        </div>
      </form>
    </div>
  );
};

export default ReviewPage;
