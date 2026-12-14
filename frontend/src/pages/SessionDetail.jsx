import React, { useState, useEffect, useCallback } from 'react';
import { useParams, Link, useNavigate, useLocation } from 'react-router-dom';
import { sessionService } from '../services/sessionService';
import { LoadingSpinner } from '../components/LoadingSpinner';
import { AlertBanner } from '../components/AlertBanner';
import { Toast } from '../components/Toast';
import {
  ArrowLeft, BookOpen, Calendar, ClipboardList, CheckCircle2,
  Clock, Edit3, ChevronRight, Search, Brain, Layers,
  AlertCircle, RefreshCw, Loader,
} from 'lucide-react';

// Backend-authored error details are normally a short, specific sentence.
// Cap what we'll render from them so an unexpectedly verbose payload (e.g.
// a raw provider/SDK error) never dumps internal details into the UI.
const MAX_PIPELINE_DETAIL_LENGTH = 200;

const describePipelineError = (err, fallback) => {
  const detail = err.response?.data?.detail;
  if (typeof detail === 'string' && detail.trim() && detail.length <= MAX_PIPELINE_DETAIL_LENGTH) {
    return detail;
  }
  return fallback;
};

// ---------------------------------------------------------------------------
// Pipeline step component
// ---------------------------------------------------------------------------
const PipelineStep = ({ step, label, sublabel, status, onAction, actionLabel, loading }) => {
  const statusStyles = {
    done: 'bg-emerald-50 border-emerald-300 dark:bg-emerald-950/40 dark:border-emerald-800/60',
    active: 'bg-blue-50 border-blue-300 dark:bg-blue-950/40 dark:border-blue-800/60',
    pending: 'bg-gray-50/80 border-gray-200 dark:bg-surface-800/50 dark:border-white/5',
    error: 'bg-red-50 border-red-300 dark:bg-red-950/40 dark:border-red-800/60',
  };
  const iconStyles = {
    done: 'text-emerald-600 dark:text-emerald-400',
    active: 'text-blue-600 dark:text-blue-400',
    pending: 'text-gray-400 dark:text-gray-500',
    error: 'text-red-600 dark:text-red-400',
  };

  return (
    <div className={`setup-step p-3 sm:p-4 rounded-xl border transition-colors ${statusStyles[status] || statusStyles.pending}`}>
      <div className={`mt-0.5 flex-shrink-0 ${iconStyles[status]}`}>
        {status === 'done'
          ? <CheckCircle2 className="w-5 h-5" />
          : <div className="w-5 h-5 rounded-full border-2 border-current flex items-center justify-center">
              <span className="text-xs font-bold">{step}</span>
            </div>
        }
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm font-bold text-gray-900 dark:text-white">{label}</p>
        {sublabel && <p className="text-xs text-gray-600 dark:text-gray-300 mt-0.5">{sublabel}</p>}
      </div>
      {status === 'active' && onAction && (
        <button
          onClick={onAction}
          disabled={loading}
          className="ui-button ui-primary disabled:opacity-60"
        >
          {loading ? <Loader className="w-3.5 h-3.5 animate-spin" /> : <ChevronRight className="w-3.5 h-3.5" />}
          {actionLabel}
        </button>
      )}
    </div>
  );
};

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------
export const SessionDetail = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();

  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [toastMessage, setToastMessage] = useState(location.state?.toast || '');

  // Pipeline state
  const [researchPlan, setResearchPlan] = useState(null);
  const [sourcesCount, setSourcesCount] = useState(0);
  const [hasPlan, setHasPlan] = useState(false);

  // Pipeline action loading states
  const [generatingResearchPlan, setGeneratingResearchPlan] = useState(false);
  const [runningResearch, setRunningResearch] = useState(false);
  const [generatingPlan, setGeneratingPlan] = useState(false);
  const [pipelineError, setPipelineError] = useState('');

  // -------------------------------------------------------------------------
  // Load session and pipeline status
  // -------------------------------------------------------------------------
  const loadSession = useCallback(async () => {
    try {
      setLoading(true);
      setError('');
      const data = await sessionService.getSession(id);
      setSession(data);
      await loadPipelineStatus();
    } catch (err) {
      setError('Failed to load session details.');
    } finally {
      setLoading(false);
    }
  }, [id]);

  const loadPipelineStatus = async () => {
    // Check research plan
    try {
      const plan = await sessionService.getResearchPlan(id);
      setResearchPlan(plan);
    } catch {
      setResearchPlan(null);
    }

    // Check research sources count
    try {
      const sources = await sessionService.getResearchSources(id);
      setSourcesCount(sources.count || sources.results?.length || 0);
    } catch {
      setSourcesCount(0);
    }

    // Check learning plan
    try {
      await sessionService.getPlan(id);
      setHasPlan(true);
    } catch {
      setHasPlan(false);
    }
  };

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  // -------------------------------------------------------------------------
  // Pipeline actions
  // -------------------------------------------------------------------------
  const handleGenerateResearchPlan = async () => {
    setPipelineError('');
    setGeneratingResearchPlan(true);
    try {
      const plan = await sessionService.generateResearchPlan(id);
      setResearchPlan(plan);
    } catch (err) {
      setPipelineError(describePipelineError(err, 'Failed to generate research plan.'));
    } finally {
      setGeneratingResearchPlan(false);
    }
  };

  const handleStartResearch = async () => {
    setPipelineError('');
    setRunningResearch(true);
    try {
      const result = await sessionService.startResearch(id);
      setSourcesCount(result.sources_count || 0);
    } catch (err) {
      setPipelineError(describePipelineError(err, 'Research failed. Please try again.'));
    } finally {
      setRunningResearch(false);
    }
  };

  const handleGeneratePlan = async (force = false) => {
    setPipelineError('');
    setGeneratingPlan(true);
    try {
      await sessionService.generatePlan(id, { force });
      setHasPlan(true);
    } catch (err) {
      if (err.response?.status === 409 && !force) {
        // Regenerating would discard completed lessons / quiz attempts —
        // ask the learner to explicitly confirm before proceeding.
        const confirmed = window.confirm(
          `${err.response.data?.detail || 'This will discard existing progress.'}\n\nRegenerate anyway?`
        );
        if (confirmed) {
          setGeneratingPlan(false);
          return handleGeneratePlan(true);
        }
      } else {
        setPipelineError(describePipelineError(err, 'Failed to generate learning plan.'));
      }
    } finally {
      setGeneratingPlan(false);
    }
  };

  // -------------------------------------------------------------------------
  // Derived pipeline steps
  // -------------------------------------------------------------------------
  const isSurveyDone = session?.is_survey_completed;
  const hasResearchPlan = !!researchPlan;
  const hasResearch = sourcesCount > 0;

  const step1Status = isSurveyDone ? 'done' : 'active';
  const step2Status = !isSurveyDone ? 'pending' : hasResearchPlan ? 'done' : 'active';
  const step3Status = !hasResearchPlan ? 'pending' : hasResearch ? 'done' : 'active';
  const step4Status = !hasResearch ? 'pending' : hasPlan ? 'done' : 'active';
  const step5Status = hasPlan ? 'active' : 'pending';

  // -------------------------------------------------------------------------
  // Render
  // -------------------------------------------------------------------------
  if (loading) {
    return (
      <div className="py-24 flex justify-center">
        <LoadingSpinner size="lg" text="Loading session details..." />
      </div>
    );
  }

  if (error || !session) {
    return (
      <div className="max-w-xl mx-auto px-4 py-16 text-center">
        <AlertBanner type="error" message={error || 'Session not found'} />
        <Link to="/dashboard" className="mt-4 inline-flex items-center gap-2 text-sm text-brand-400 hover:text-brand-300 font-semibold">
          <ArrowLeft className="w-4 h-4" /> Return to Dashboard
        </Link>
      </div>
    );
  }

  const survey = session.survey;

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-10">
      <Toast message={toastMessage} type="success" onClose={() => setToastMessage('')} />

      {/* Back */}
      <div className="flex items-center justify-between mb-6">
        <button
          onClick={() => navigate('/dashboard')}
          className="inline-flex items-center gap-1.5 text-sm text-gray-600 hover:text-gray-900 dark:text-gray-400 dark:hover:text-white transition-colors"
        >
          <ArrowLeft className="w-4 h-4" /> Library
        </button>
      </div>

      {/* Header card */}
      <div className="bg-white dark:bg-surface-800/90 border border-gray-200 dark:border-white/10 rounded-xl p-6 sm:p-10 mb-8 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-6">
          <div className="min-w-0">
            <div className="flex items-center gap-2 mb-3 flex-wrap">
              {isSurveyDone ? (
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-500/15 text-emerald-800 dark:text-emerald-300 border border-emerald-500/30">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Survey Complete
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-amber-500/15 text-amber-800 dark:text-amber-300 border border-amber-500/30">
                  <Clock className="w-3.5 h-3.5" /> Survey Pending
                </span>
              )}
              {session.status === 'COMPLETED' && (
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-green-500/15 text-green-800 dark:text-green-300 border border-green-500/30">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Completed
                </span>
              )}
            </div>

            <h1 className="text-3xl sm:text-4xl font-extrabold text-gray-900 dark:text-white tracking-tight break-words">
              {session.topic}
            </h1>
            <p className="text-gray-600 dark:text-gray-300 text-sm mt-2 max-w-2xl leading-relaxed">
              {session.objective}
            </p>
            <div className="flex items-center flex-wrap gap-3 text-xs text-gray-500 dark:text-gray-400 mt-6 pt-4 border-t border-gray-100 dark:border-white/10">
              <span className="flex items-center gap-1.5">
                <Calendar className="w-4 h-4 text-gray-400" />
                Created {new Date(session.created_at).toLocaleDateString()}
              </span>
              
            </div>
          </div>

          <div className="flex flex-col gap-3 shrink-0">
            {session.status !== 'COMPLETED' && <Link
              to={`/sessions/${session.id}/survey`}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-gray-100 hover:bg-gray-200 text-gray-800 border-gray-200 dark:bg-surface-700 dark:hover:bg-surface-600 dark:text-white font-semibold text-sm transition-all border dark:border-white/10 justify-center"
            >
              <Edit3 className="w-4 h-4" />
              {isSurveyDone ? 'Update Preferences' : 'Complete Survey'}
            </Link>}

            {hasPlan && (
              <Link
                to={`/sessions/${session.id}/learn`}
                className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-brand-600 hover:bg-brand-700 text-white font-semibold text-sm shadow-lg transition-all justify-center"
              >
                <BookOpen className="w-4 h-4" />
                Open classroom
              </Link>
            )}

            {session.status === 'COMPLETED' && (
              <Link
                to={`/sessions/${session.id}/review`}
                className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-sm transition-all justify-center"
              >
                <CheckCircle2 className="w-4 h-4" />
                View Review
              </Link>
            )}
          </div>
        </div>
      </div>

      {/* ------------------------------------------------------------------ */}
      {/* Research → Learning pipeline */}
      {/* ------------------------------------------------------------------ */}
      <div className="bg-white dark:bg-surface-800/60 border border-gray-200 dark:border-white/10 rounded-xl p-6 sm:p-8 shadow-sm mb-8">
        <div className="flex items-center gap-3 mb-6 pb-4 border-b border-gray-100 dark:border-white/10">
          <div className="w-10 h-10 rounded-xl bg-brand-500/10 text-brand-600 dark:text-brand-400 flex items-center justify-center border border-brand-500/20">
            <Layers className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-gray-900 dark:text-white">Session setup</h2>
            <p className="text-xs text-gray-600 dark:text-gray-400">Complete each step to enter the classroom</p>
          </div>
          <button
            onClick={loadSession}
            className="ml-auto text-gray-400 hover:text-gray-700 dark:hover:text-white transition-colors p-1.5 rounded-lg"
            title="Refresh status"
            aria-label="Refresh status"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>

        {pipelineError && (
          <div className="mb-4 p-3 bg-red-50 border border-red-200 text-red-800 dark:bg-red-500/10 dark:border-red-500/30 dark:text-red-300 rounded-xl flex items-start gap-2 text-sm">
            <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
            {pipelineError}
          </div>
        )}

        <div className="space-y-3">
          {/* Step 1 — Survey */}
          <PipelineStep
            step={1}
            label="Learning preferences"
            sublabel={isSurveyDone ? 'Survey answers recorded and synced to profile.' : 'Answer questions to personalise your learning.'}
            status={step1Status}
            onAction={() => navigate(`/sessions/${id}/survey`)}
            actionLabel="Go to Survey"
            loading={false}
          />

          {/* Step 2 — Research Plan */}
          <PipelineStep
            step={2}
            label="Generate Research Plan"
            sublabel={
              hasResearchPlan
                ? `Plan ready — ${researchPlan.web_queries?.length || 0} web, ${researchPlan.academic_queries?.length || 0} academic, ${researchPlan.video_queries?.length || 0} video queries.`
                : 'AI creates personalised search queries from your survey answers.'
            }
            status={step2Status}
            onAction={handleGenerateResearchPlan}
            actionLabel={generatingResearchPlan ? 'Generating…' : 'Generate Plan'}
            loading={generatingResearchPlan}
          />

          {/* Step 3 — Research */}
          <PipelineStep
            step={3}
            label="Gather Research Sources"
            sublabel={
              hasResearch
                ? `${sourcesCount} source${sourcesCount !== 1 ? 's' : ''} gathered from Wikipedia, arXiv, and web.`
                : 'Fetch content from Wikipedia, arXiv, and Apify web/video.'
            }
            status={step3Status}
            onAction={handleStartResearch}
            actionLabel={runningResearch ? 'Researching…' : 'Start Research'}
            loading={runningResearch}
          />

          {/* Step 4 — Learning Plan */}
          <PipelineStep
            step={4}
            label="Generate Learning Plan"
            sublabel={
              hasPlan
                ? 'Curriculum generated and indexed into RAG.'
                : 'AI builds a personalized curriculum from research + survey context.'
            }
            status={step4Status}
            onAction={() => handleGeneratePlan()}
            actionLabel={generatingPlan ? 'Generating…' : 'Generate Curriculum'}
            loading={generatingPlan}
          />

          {/* Step 5 — Open classroom */}
          <PipelineStep
            step={5}
            label="Open classroom"
            sublabel={hasPlan ? 'Your personalized curriculum is ready.' : 'Available once your curriculum is generated.'}
            status={step5Status}
            onAction={() => navigate(`/sessions/${id}/learn`)}
            actionLabel="Start Learning"
            loading={false}
          />
        </div>
      </div>

      {/* ------------------------------------------------------------------ */}
      {/* Survey preferences */}
      {/* ------------------------------------------------------------------ */}
      {survey && survey.questions && survey.questions.length > 0 && (
        <div className="bg-white dark:bg-surface-800/60 border border-gray-200 dark:border-white/10 rounded-xl p-6 sm:p-8 shadow-sm">
          <div className="flex items-center justify-between mb-6 pb-4 border-b border-gray-100 dark:border-white/10">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-brand-500/10 text-brand-600 dark:text-brand-400 flex items-center justify-center border border-brand-500/20">
                <ClipboardList className="w-5 h-5" />
              </div>
              <div>
                <h2 className="text-lg font-bold text-gray-900 dark:text-white">Diagnostic Survey Preferences</h2>
                <p className="text-xs text-gray-600 dark:text-gray-400">Persisted learning constraints</p>
              </div>
            </div>
            {session.status !== 'COMPLETED' && <Link
              to={`/sessions/${session.id}/survey`}
              className="text-xs font-semibold text-brand-600 hover:text-brand-700 dark:text-brand-400 dark:hover:text-brand-300 transition-colors"
            >
              Modify →
            </Link>}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {survey.questions.map((q) => {
              const ans = q.user_answer;
              const hasAnswer = ans && (ans.selected_options?.length > 0 || ans.text_response);
              return (
                <div key={q.id} className="p-4 rounded-xl bg-gray-50 dark:bg-white/[0.02] border border-gray-200 dark:border-white/5">
                  <p className="text-xs font-medium text-gray-700 dark:text-gray-300 mb-3">{q.question_text}</p>
                  {hasAnswer ? (
                    <div>
                      {ans.selected_options?.map((opt, i) => (
                        <span key={i} className="inline-block mr-1.5 mb-1.5 px-3 py-1 rounded-lg bg-brand-50 text-brand-800 border border-brand-200 dark:bg-brand-500/20 dark:text-brand-300 dark:border-brand-500/30 text-xs font-semibold">
                          {opt}
                        </span>
                      ))}
                      {ans.text_response && (
                        <p className="text-xs text-gray-800 dark:text-gray-200 mt-1 italic">"{ans.text_response}"</p>
                      )}
                    </div>
                  ) : (
                    <span className="text-xs text-amber-700 dark:text-amber-400/80 italic">Not answered yet</span>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
