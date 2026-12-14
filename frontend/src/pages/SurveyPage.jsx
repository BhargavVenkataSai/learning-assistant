import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { sessionService } from '../services/sessionService';
import { LoadingSpinner } from '../components/LoadingSpinner';
import { AlertBanner } from '../components/AlertBanner';
import { Toast } from '../components/Toast';
import {
  CheckCircle,
  HelpCircle,
  ArrowRight,
  ArrowLeft,
  CheckCircle2,
  ListChecks,
  Layers,
  Save,
} from 'lucide-react';

export const SurveyPage = () => {
  const { id: sessionId } = useParams();
  const navigate = useNavigate();

  const [survey, setSurvey] = useState(null);
  const [session, setSession] = useState(null);
  const [answers, setAnswers] = useState({});
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [toastMessage, setToastMessage] = useState('');

  useEffect(() => {
    const fetchSurveyData = async () => {
      try {
        setLoading(true);
        setError('');

        const [sessionData, surveyData] = await Promise.all([
          sessionService.getSession(sessionId),
          sessionService.getSurvey(sessionId),
        ]);

        setSession(sessionData);
        setSurvey(surveyData);

        // Pre-populate answers from backend if existing
        const initialAnswers = {};
        surveyData.questions.forEach((q) => {
          if (q.user_answer) {
            initialAnswers[q.id] = {
              selected_options: q.user_answer.selected_options || [],
              text_response: q.user_answer.text_response || '',
            };
          } else {
            initialAnswers[q.id] = {
              selected_options: [],
              text_response: '',
            };
          }
        });
        setAnswers(initialAnswers);
      } catch (err) {
        console.error(err);
        setError('Failed to load survey. Please ensure you have permission to access this session.');
      } finally {
        setLoading(false);
      }
    };

    fetchSurveyData();
  }, [sessionId]);

  const handleSingleChoice = (questionId, option) => {
    setAnswers((prev) => ({
      ...prev,
      [questionId]: {
        ...prev[questionId],
        selected_options: [option],
      },
    }));
  };

  const handleMultiChoice = (questionId, option) => {
    setAnswers((prev) => {
      const current = prev[questionId]?.selected_options || [];
      const updated = current.includes(option)
        ? current.filter((item) => item !== option)
        : [...current, option];
      return {
        ...prev,
        [questionId]: {
          ...prev[questionId],
          selected_options: updated,
        },
      };
    });
  };

  const handleTextChange = (questionId, text) => {
    setAnswers((prev) => ({
      ...prev,
      [questionId]: {
        ...prev[questionId],
        text_response: text,
      },
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    // Format payload for backend
    const answersPayload = Object.entries(answers).map(([qId, ans]) => ({
      question_id: qId,
      selected_options: ans.selected_options || [],
      text_response: ans.text_response || '',
    }));

    // Validate that required single/multi choice questions are answered
    for (const q of survey.questions) {
      const ans = answers[q.id];
      if (q.question_type === 'SINGLE_CHOICE' && (!ans || ans.selected_options.length === 0)) {
        setError(`Please select an option for: "${q.question_text}"`);
        return;
      }
      if (q.question_type === 'MULTI_CHOICE' && (!ans || ans.selected_options.length === 0)) {
        setError(`Please select at least one choice for: "${q.question_text}"`);
        return;
      }
    }

    try {
      setSubmitting(true);
      await sessionService.submitSurvey(sessionId, answersPayload);
      
      // Navigate to the session pipeline (research plan → research → curriculum)
      navigate(`/sessions/${sessionId}`, {
        state: {
          toast: 'Survey preferences saved successfully! Welcome to the classroom.',
        },
      });
    } catch (err) {
      console.error(err);
      setError(
        err.response?.data?.detail ||
        err.response?.data?.answers?.[0] ||
        'Failed to save survey answers. Please try again.'
      );
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="py-24 flex justify-center">
        <LoadingSpinner size="lg" text="Loading diagnostic survey..." />
      </div>
    );
  }

  if (error && !survey) {
    return (
      <div className="max-w-xl mx-auto px-4 py-16 text-center">
        <AlertBanner type="error" message={error} />
        <Link
          to="/dashboard"
          className="inline-flex items-center space-x-2 text-sm text-brand-400 hover:text-brand-300 font-semibold"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Return to Dashboard</span>
        </Link>
      </div>
    );
  }

  const isCompleted = survey?.is_completed;
  const requiredQuestions = survey.questions.filter(question => question.question_type !== 'TEXT');
  const answeredQuestions = requiredQuestions.filter(question => answers[question.id]?.selected_options.length).length;

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-10">
      {/* Floating Toast Notification */}
      <Toast
        message={toastMessage}
        type="success"
        onClose={() => setToastMessage('')}
      />

      {/* Top Breadcrumb */}
      <div className="flex items-center gap-3 flex-wrap justify-between mb-5">
        <Link
          to={`/sessions/${sessionId}`}
          className="inline-flex items-center space-x-1.5 text-sm text-gray-600 hover:text-gray-900 dark:text-gray-400 dark:hover:text-white transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Session</span>
        </Link>

        <span className="text-xs px-3 py-1 rounded-full bg-brand-500/10 text-brand-700 dark:text-brand-400 font-semibold border border-brand-500/20">
          Learning preferences
        </span>
      </div>

      {/* Header Banner */}
      <div className="bg-white dark:bg-surface-800/90 border border-gray-200 dark:border-white/10 rounded-xl p-6 sm:p-8 mb-8 shadow-sm">
        <div className="flex items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <span className="text-xs font-bold uppercase tracking-wider text-brand-600 dark:text-brand-400">
                Learning Topic
              </span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-gray-900 dark:text-white tracking-tight break-words">
              {session?.topic}
            </h1>
            {session?.objective && (
              <p className="text-sm text-gray-600 dark:text-gray-400 mt-1.5 flex items-center gap-2">
                <span className="text-gray-500 font-medium">Objective:</span> {session.objective}
              </p>
            )}
          </div>

          <div className="hidden sm:flex items-center justify-center w-12 h-12 rounded-xl bg-brand-500/10 text-brand-600 dark:text-brand-400 border border-brand-500/20">
            <Layers className="w-6 h-6" />
          </div>
        </div>
      </div>

      <AlertBanner type="error" message={error} onClose={() => setError('')} />

      {requiredQuestions.length > 0 && (
        <div className="survey-progress">
          <span>{answeredQuestions} of {requiredQuestions.length} required questions answered</span>
          <progress value={answeredQuestions} max={requiredQuestions.length} aria-label="Survey progress" />
        </div>
      )}

      {/* Survey Form */}
      <form onSubmit={handleSubmit} className="space-y-8">
        {survey?.questions.map((question, index) => {
          const currentAns = answers[question.id] || { selected_options: [], text_response: '' };

          return (
            <div
              key={question.id}
              className="bg-white dark:bg-surface-800/70 border border-gray-200 dark:border-white/10 rounded-xl p-6 sm:p-8 shadow-sm transition-all hover:border-gray-300 dark:hover:border-white/20"
            >
              <div className="flex items-start justify-between flex-wrap gap-2 mb-4">
                <div className="flex items-center gap-3">
                  <span className="flex items-center justify-center w-7 h-7 rounded-full bg-brand-500/15 text-brand-700 dark:text-brand-400 text-xs font-bold">
                    {index + 1}
                  </span>
                  <h3 className="text-base sm:text-lg font-semibold text-gray-900 dark:text-white">
                    {question.question_text}
                  </h3>
                </div>

                <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-gray-100 dark:bg-white/5 text-gray-700 dark:text-gray-400 font-semibold shrink-0">
                  {question.question_type === 'SINGLE_CHOICE'
                    ? 'Single Select'
                    : question.question_type === 'MULTI_CHOICE'
                    ? 'Multiple Select'
                    : 'Open Response'}
                </span>
              </div>

              {/* Single Choice Options */}
              {question.question_type === 'SINGLE_CHOICE' && (
                <div className="grid grid-cols-1 gap-2.5 mt-4">
                  {question.options.map((option, optIdx) => {
                    const isSelected = currentAns.selected_options.includes(option);
                    return (
                      <button
                        type="button"
                        key={optIdx}
                        onClick={() => handleSingleChoice(question.id, option)}
                        aria-pressed={isSelected}
                        className={`w-full text-left p-4 rounded-xl border text-sm font-medium transition-all flex items-center justify-between ${
                          isSelected
                            ? 'bg-brand-50 border-brand-500 text-brand-950 dark:bg-brand-600/20 dark:border-brand-500 dark:text-white shadow-sm'
                            : 'bg-gray-50/70 dark:bg-white/[0.03] border-gray-200 dark:border-white/10 text-gray-800 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-white/[0.06] hover:text-gray-900 dark:hover:text-white'
                        }`}
                      >
                        <span>{option}</span>
                        <div
                          className={`w-5 h-5 rounded-full border flex items-center justify-center transition-colors ${
                            isSelected
                              ? 'border-brand-500 bg-brand-600 text-white dark:border-brand-400 dark:bg-brand-500'
                              : 'border-gray-400 dark:border-gray-500'
                          }`}
                        >
                          {isSelected && <CheckCircle className="w-3.5 h-3.5" />}
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}

              {/* Multiple Choice Options */}
              {question.question_type === 'MULTI_CHOICE' && (
                <div className="grid grid-cols-1 gap-2.5 mt-4">
                  {question.options.map((option, optIdx) => {
                    const isSelected = currentAns.selected_options.includes(option);
                    return (
                      <button
                        type="button"
                        key={optIdx}
                        onClick={() => handleMultiChoice(question.id, option)}
                        aria-pressed={isSelected}
                        className={`w-full text-left p-4 rounded-xl border text-sm font-medium transition-all flex items-center justify-between ${
                          isSelected
                            ? 'bg-brand-50 border-brand-500 text-brand-950 dark:bg-brand-600/20 dark:border-brand-500 dark:text-white shadow-sm'
                            : 'bg-gray-50/70 dark:bg-white/[0.03] border-gray-200 dark:border-white/10 text-gray-800 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-white/[0.06] hover:text-gray-900 dark:hover:text-white'
                        }`}
                      >
                        <span>{option}</span>
                        <div
                          className={`w-5 h-5 rounded-md border flex items-center justify-center transition-colors ${
                            isSelected
                              ? 'border-brand-500 bg-brand-600 text-white dark:border-brand-400 dark:bg-brand-500'
                              : 'border-gray-400 dark:border-gray-500'
                          }`}
                        >
                          {isSelected && <CheckCircle className="w-3.5 h-3.5" />}
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}

              {/* Text Input */}
              {question.question_type === 'TEXT' && (
                <div className="mt-4">
                  <textarea
                    rows={3}
                    value={currentAns.text_response}
                    onChange={(e) => handleTextChange(question.id, e.target.value)}
                    placeholder="Enter any specific requirements, libraries, or topics here..."
                    className="w-full px-4 py-3 bg-white dark:bg-white/5 border border-gray-300 dark:border-white/10 rounded-xl text-gray-900 dark:text-white text-sm placeholder-gray-400 dark:placeholder-gray-500 focus:outline-none focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-colors resize-none"
                  />
                </div>
              )}
            </div>
          );
        })}

        <div className="flex flex-col sm:flex-row items-center justify-between gap-4 pt-4 border-t border-gray-200 dark:border-white/10">
          <Link
            to={`/sessions/${sessionId}`}
            className="w-full sm:w-auto text-center px-6 py-3.5 rounded-xl bg-gray-100 hover:bg-gray-200 dark:bg-white/5 dark:hover:bg-white/10 text-gray-800 dark:text-gray-300 text-sm font-semibold transition-colors"
          >
            Cancel & Return
          </Link>

          <button
            type="submit"
            disabled={submitting || session?.status === 'COMPLETED'}
            className="w-full sm:w-auto px-8 py-3.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-bold transition-all disabled:opacity-50 flex items-center justify-center space-x-2"
          >
            {submitting ? (
              <>
                <div className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                <span>Saving Preferences...</span>
              </>
            ) : (
              <>
                <Save className="w-4 h-4" />
                <span>{isCompleted ? 'Update Preferences' : 'Save & Enter Classroom'}</span>
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
};
