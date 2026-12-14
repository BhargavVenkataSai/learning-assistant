import React, { useState, useEffect, useCallback, useRef, lazy, Suspense } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import { sessionService } from '../services/sessionService';
import { LoadingSpinner } from '../components/LoadingSpinner';
import {
  BookOpen, CheckCircle, ChevronRight, ArrowLeft,
  PlayCircle, FileText, CheckSquare, AlertCircle,
  Award, BarChart2, ChevronDown, Clock3, ExternalLink, List, ArrowRight,
} from 'lucide-react';

const MermaidDiagram = lazy(() => import('../components/MermaidDiagram'));

// ---------------------------------------------------------------------------
// Progress bar component
// ---------------------------------------------------------------------------
const ProgressBar = ({ progress }) => {
  if (!progress) return null;
  const { completed_modules, total_modules, progress_percentage } = progress;
  return (
    <div className="course-progress">
      <div className="course-progress-label">
        <span>{completed_modules} of {total_modules} complete</span>
        <span>{progress_percentage}%</span>
      </div>
      <div className="course-progress-track" role="progressbar" aria-label="Course progress" aria-valuenow={progress_percentage}>
        <div
          className="course-progress-fill"
          style={{ width: `${progress_percentage}%` }}
        />
      </div>
    </div>
  );
};

// ---------------------------------------------------------------------------
// Inline citation renderer — safely replaces [1] markers with links
// ---------------------------------------------------------------------------
const CitationContext = React.createContext(null);

const CitationMarker = ({ number }) => {
  const { citations, openCitation, selected } = React.useContext(CitationContext);
  const cit = citations.find(c => c.inline_ref_id === String(number));
  if (!cit || !cit.source_url) {
    return <sup className="text-blue-500">[{number}]</sup>;
  }
  return (
    <sup>
      <button
        type="button"
        className="citation-trigger"
        aria-label={`Open source ${number}`}
        aria-expanded={selected?.id === cit.id}
        onClick={event => openCitation(cit, event.currentTarget)}
      >
        [{number}]
      </button>
    </sup>
  );
};

/**
 * Replace [N]-style citation markers within a block's already-parsed text
 * children with CitationMarker components, leaving any sibling inline
 * elements (bold, italic, code, links) that react-markdown already
 * rendered for this block untouched.
 */
const withCitationMarkers = (children) =>
  React.Children.map(children, (child, i) => {
    if (typeof child !== 'string') return child;
    const parts = child.split(/(\[\d+[a-z]?\])/g);
    if (parts.length === 1) return child;
    return parts.map((part, idx) => {
      const match = part.match(/^\[(\d+[a-z]?)\]$/);
      if (match) {
        return <CitationMarker key={`${i}-${idx}`} number={match[1]} />;
      }
      return part;
    });
  });

const PROSE_CLASS =
  'prose prose-blue max-w-none prose-headings:font-bold prose-headings:text-gray-900 dark:prose-headings:text-white text-gray-800 dark:text-gray-200 prose-a:text-blue-600 dark:prose-a:text-blue-400 prose-code:text-brand-600 dark:prose-code:text-brand-300 dark:prose-invert';

const citationComponents = {
  p: ({ children }) => <p>{withCitationMarkers(children)}</p>,
  li: ({ children }) => <li>{withCitationMarkers(children)}</li>,
};

/** Render lesson markdown in a single pass, replacing [N] citation markers inline. */
const MarkdownWithCitations = ({ content, citations }) => {
  const [selected, setSelected] = useState(null);
  const trigger = useRef(null);
  const sourcePanel = useRef(null);
  const closeButton = useRef(null);

  function openCitation(citation, button) {
    trigger.current = button;
    setSelected(citation);
  }

  function closeCitation() {
    setSelected(null);
    trigger.current?.focus();
  }

  useEffect(() => {
    if (selected) {
      closeButton.current?.focus({ preventScroll: true });
      sourcePanel.current?.scrollIntoView({ block: 'nearest' });
    }
  }, [selected]);

  if (!citations || citations.length === 0) {
    return (
      <div className={PROSE_CLASS}>
        <ReactMarkdown>{content}</ReactMarkdown>
      </div>
    );
  }

  return (
    <div className={`study-reading${selected ? ' with-source' : ''}`}>
      <div className={PROSE_CLASS}>
        <CitationContext.Provider value={{ citations, openCitation, selected }}>
          <ReactMarkdown components={citationComponents}>{content}</ReactMarkdown>
        </CitationContext.Provider>
      </div>
      {selected && (
        <aside ref={sourcePanel} className="study-source" aria-label={`Source ${selected.inline_ref_id}`}
          onKeyDown={event => { if (event.key === 'Escape') closeCitation(); }}>
          <div className="study-source-top"><p>Source {selected.inline_ref_id}</p>
            <button ref={closeButton} type="button" className="ui-button ui-secondary" onClick={closeCitation}>Close</button>
          </div>
          <h2>{selected.source_title || 'Lesson reference'}</h2>
          {selected.claim_text && <p>{selected.claim_text}</p>}
          {/^https?:\/\//i.test(selected.source_url) && (
            <a className="study-text-link" href={selected.source_url} target="_blank" rel="noopener noreferrer">Read the source ↗</a>
          )}
        </aside>
      )}
    </div>
  );
};

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------
const LearnPage = () => {
  const { sessionId } = useParams();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const resumeLesson = searchParams.get('activity') === 'lesson';

  // Plan & navigation
  const [loading, setLoading] = useState(true);
  const [planError, setPlanError] = useState(null);
  const [plan, setPlan] = useState(null);
  const [activeModuleId, setActiveModuleId] = useState(null);
  const [outlineOpen, setOutlineOpen] = useState(false);
  const contentStart = useRef(null);
  const activityRequest = useRef(0);
  const planRequest = useRef(0);
  const activeModuleIndex = plan?.modules?.findIndex(module => module.id === activeModuleId) ?? -1;
  const activeModule = plan?.modules?.[activeModuleIndex];
  const nextModule = plan?.modules?.[activeModuleIndex + 1];
  const [view, setView] = useState('curriculum'); // 'curriculum' | 'lesson' | 'quiz'

  // Progress (persisted from DB)
  const [progress, setProgress] = useState(null);

  // Lesson
  const [lesson, setLesson] = useState(null);
  const [lessonLoading, setLessonLoading] = useState(false);
  const [lessonError, setLessonError] = useState(null);
  const [completingLesson, setCompletingLesson] = useState(false);

  // Quiz
  const [quiz, setQuiz] = useState(null);
  const [quizLoading, setQuizLoading] = useState(false);
  const [quizError, setQuizError] = useState(null);
  // quizAnswers: { [question_id]: option_id }
  const [quizAnswers, setQuizAnswers] = useState({});
  const [quizResult, setQuizResult] = useState(null);
  const [quizSubmitting, setQuizSubmitting] = useState(false);
  const [pastAttempts, setPastAttempts] = useState([]);

  // Session completion
  const allComplete = Boolean(plan?.modules?.length && plan.modules.every(module => module.is_completed));

  // -------------------------------------------------------------------------
  // Load plan on mount
  // -------------------------------------------------------------------------
  useEffect(() => {
    activityRequest.current += 1;
    setView('curriculum');
    setOutlineOpen(false);
    loadPlanAndProgress();
    return () => {
      planRequest.current += 1;
      activityRequest.current += 1;
    };
  }, [sessionId, resumeLesson]);

  const loadPlanAndProgress = async () => {
    const request = ++planRequest.current;
    setLoading(true);
    setPlanError(null);
    try {
      const [planData, progressData] = await Promise.all([
        sessionService.getPlan(sessionId).catch(async (err) => {
          if (err.response?.status === 404) {
            // Plan not yet generated — guide user back to session detail
            return null;
          }
          throw err;
        }),
        sessionService.getProgress(sessionId).catch(() => null),
      ]);
      if (request !== planRequest.current) return;

      if (!planData) {
        setPlanError('No learning plan found. Please complete research and generate a plan from the session page first.');
        setLoading(false);
        return;
      }

      setPlan(planData);
      setProgress(progressData);

      if (planData.modules?.length > 0) {
        const firstIncomplete = planData.modules.find(module => !module.is_completed);
        const module = firstIncomplete || planData.modules[0];
        setActiveModuleId(module.id);
        if (resumeLesson) handleOpenLesson(module, { focus: false });
      }

    } catch (err) {
      if (request === planRequest.current) setPlanError('Failed to load learning plan. Please try again.');
    } finally {
      if (request === planRequest.current) setLoading(false);
    }
  };

  const refreshProgress = useCallback(async () => {
    try {
      const [progressData, planData] = await Promise.all([
        sessionService.getProgress(sessionId),
        sessionService.getPlan(sessionId),
      ]);
      setProgress(progressData);
      // Update module completion state in plan without full reload
      if (planData?.modules) {
        setPlan(planData);
      }
    } catch (err) {
      // Non-critical — silently ignore
    }
  }, [sessionId]);

  // -------------------------------------------------------------------------
  // Lesson
  // -------------------------------------------------------------------------
  const focusActivity = () => {
    requestAnimationFrame(() => {
      contentStart.current?.focus({ preventScroll: true });
      contentStart.current?.scrollIntoView({ block: 'start' });
    });
  };

  const selectModule = (module) => {
    activityRequest.current += 1;
    setActiveModuleId(module.id);
    setPastAttempts([]);
    setOutlineOpen(false);
    setView('curriculum');
    focusActivity();
  };

  const handleOpenLesson = async (module, { focus = true } = {}) => {
    const request = ++activityRequest.current;
    setActiveModuleId(module.id);
    setView('lesson');
    if (focus) focusActivity();
    setLessonLoading(true);
    setLessonError(null);
    setLesson(null);
    setQuiz(null);
    setQuizResult(null);
    setQuizAnswers({});

    try {
      const data = await sessionService.getLesson(module.id).catch(async (err) => {
        if (err.response?.status === 404) {
          return sessionService.generateLesson(module.id);
        }
        throw err;
      });
      if (request === activityRequest.current) setLesson(data);
    } catch (err) {
      if (request === activityRequest.current) {
        setLessonError(err.response?.data?.detail || 'Could not load the lesson. Try again.');
      }
    } finally {
      if (request === activityRequest.current) setLessonLoading(false);
    }
  };

  const handleCompleteLesson = async () => {
    if (!lesson || lesson.is_completed || completingLesson) return;
    setCompletingLesson(true);
    setLessonError(null);
    try {
      const result = await sessionService.completeLesson(lesson.id);
      // Update local lesson state
      setLesson(prev => ({ ...prev, is_completed: true, completed_at: new Date().toISOString() }));
      // Update module completion in sidebar
      if (result.module_completed) {
        setPlan(prev => ({
          ...prev,
          modules: prev.modules.map(m =>
            m.id === result.module_id ? { ...m, is_completed: true } : m
          ),
        }));
      }
      await refreshProgress();
    } catch {
      setLessonError('Could not mark the lesson complete. Try again.');
    } finally {
      setCompletingLesson(false);
    }
  };

  // -------------------------------------------------------------------------
  // Quiz
  // -------------------------------------------------------------------------
  const handleOpenQuiz = async (module) => {
    const mod = module || activeModule;
    if (!mod) return;
    const request = ++activityRequest.current;
    setActiveModuleId(mod.id);
    setView('quiz');
    focusActivity();
    setQuizLoading(true);
    setQuizError(null);
    setQuiz(null);
    setQuizAnswers({});
    setQuizResult(null);

    try {
      const [quizData, attempts] = await Promise.all([
        sessionService.getQuiz(mod.id).catch(async (err) => {
          if (err.response?.status === 404) {
            return sessionService.generateQuiz(mod.id);
          }
          throw err;
        }),
        sessionService.getQuizAttempts(mod.id).catch(() => ({ results: [] })),
      ]);
      if (request === activityRequest.current) {
        setQuiz(quizData);
        setPastAttempts(attempts.results || []);
      }
    } catch {
      if (request === activityRequest.current) setQuizError('Could not load the quiz. Try again.');
    } finally {
      if (request === activityRequest.current) setQuizLoading(false);
    }
  };

  const handleQuizOptionSelect = (questionId, optionId) => {
    setQuizAnswers(prev => ({ ...prev, [questionId]: optionId }));
  };

  const handleQuizSubmit = async () => {
    setQuizSubmitting(true);
    try {
      // Build payload: [{ question_id, option_id }]
      const answersPayload = Object.entries(quizAnswers).map(([question_id, option_id]) => ({
        question_id,
        option_id,
      }));
      const result = await sessionService.submitQuiz(activeModule.id, answersPayload);
      setQuizResult(result);

      // If passed, mark module complete
      if (result.passed) {
        await sessionService.completeModule(activeModule.id);
        setPlan(prev => ({
          ...prev,
          modules: prev.modules.map(m =>
            m.id === activeModule.id ? { ...m, is_completed: true } : m
          ),
        }));
        await refreshProgress();
      }

      // Refresh attempt list
      const attempts = await sessionService.getQuizAttempts(activeModule.id).catch(() => ({ results: [] }));
      setPastAttempts(attempts.results || []);
    } catch (err) {
      setQuizError('Failed to submit quiz. Please try again.');
    } finally {
      setQuizSubmitting(false);
    }
  };

  const handleRetakeQuiz = () => {
    setQuizAnswers({});
    setQuizResult(null);
  };

  // -------------------------------------------------------------------------
  // Computed helpers
  // -------------------------------------------------------------------------
  const answeredCount = quiz ? Object.keys(quizAnswers).length : 0;
  const allAnswered = quiz ? answeredCount === quiz.questions.length : false;

  // -------------------------------------------------------------------------
  // Render states
  // -------------------------------------------------------------------------
  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen bg-gray-50 dark:bg-surface-900">
        <LoadingSpinner size="lg" text="Loading your learning plan..." />
      </div>
    );
  }

  if (planError) {
    return (
      <div className="max-w-xl mx-auto px-4 py-20 text-center">
        <AlertCircle className="w-12 h-12 text-amber-500 mx-auto mb-4" />
        <h2 className="text-xl font-bold text-gray-900 dark:text-white mb-2">Plan not ready</h2>
        <p className="text-gray-600 dark:text-gray-400 mb-6">{planError}</p>
        <button
          onClick={() => navigate(`/sessions/${sessionId}`)}
          className="px-6 py-2.5 bg-gray-900 dark:bg-surface-700 text-white rounded-xl font-medium hover:bg-gray-800 dark:hover:bg-surface-600 transition-colors"
        >
          Go to Session
        </button>
      </div>
    );
  }

  // -------------------------------------------------------------------------
  // All-complete banner
  // -------------------------------------------------------------------------
  const AllCompleteBanner = () => (
    <div className="course-finished">
      <div className="flex items-start gap-3">
        <Award className="w-5 h-5 text-green-600 flex-shrink-0 mt-0.5" />
        <div>
          <p className="text-sm font-semibold text-green-800">Learning complete!</p>
          <button
            onClick={() => navigate(`/sessions/${sessionId}/review`)}
            className="mt-2 text-xs font-medium text-green-700 hover:text-green-900 underline underline-offset-2"
          >
            Submit your learning review →
          </button>
        </div>
      </div>
    </div>
  );

  // -------------------------------------------------------------------------
  // Main layout
  // -------------------------------------------------------------------------
  return (
    <div className="classroom page-shell">
      <div className="classroom-path" aria-label="Classroom location">
        <button onClick={() => navigate(`/sessions/${sessionId}`)} className="ui-back">
          <ArrowLeft size={16} aria-hidden="true" /> Session overview
        </button>
        <span className="classroom-path-divider" aria-hidden="true">/</span>
        <span>Classroom</span>
      </div>
      <div className="classroom-grid">
        <aside className="course-outline" aria-label="Course outline">
          <div className="course-header">
            <div>
              <p className="course-label">Course outline</p>
              <h2>{plan?.title}</h2>
            </div>
            <button
              type="button"
              className="outline-toggle ui-button ui-secondary"
              aria-expanded={outlineOpen}
              aria-controls="course-modules"
              onClick={() => setOutlineOpen(open => !open)}
            >
              <List size={17} aria-hidden="true" />
              <span>Modules</span>
              <ChevronDown size={15} aria-hidden="true" />
            </button>
          </div>
          <ProgressBar progress={progress} />
          {allComplete && <AllCompleteBanner />}
          <ol id="course-modules" className={`course-modules ${outlineOpen ? 'is-open' : ''}`}>
            {plan?.modules?.map((module, index) => (
              <li key={module.id}>
                <button
                  type="button"
                  className={`course-module ${module.id === activeModuleId ? 'is-active' : ''}`}
                  aria-current={module.id === activeModuleId ? 'step' : undefined}
                  disabled={completingLesson || quizSubmitting}
                  onClick={() => selectModule(module)}
                >
                  <span className={`module-number ${module.is_completed ? 'is-complete' : ''}`}>
                    {module.is_completed ? <CheckCircle size={17} aria-label="Completed" /> : index + 1}
                  </span>
                  <span>{module.title}</span>
                </button>
              </li>
            ))}
          </ol>
        </aside>

        <section className="course-workspace" aria-label="Module workspace">
          <div className="course-workspace-inner" ref={contentStart} tabIndex={-1}>
          {/* ============================================================ */}
          {/* VIEW: Curriculum module overview */}
          {/* ============================================================ */}
          {view === 'curriculum' && activeModule && (
            <div>
              <header className="module-intro">
                <div className="module-meta">
                  <span>Module {activeModuleIndex + 1} of {plan.modules.length}</span>
                  <span><Clock3 size={15} aria-hidden="true" /> {activeModule.estimated_minutes} min</span>
                  {activeModule.is_completed && (
                    <span className="module-complete"><CheckCircle size={15} aria-hidden="true" /> Completed</span>
                  )}
                </div>
                <h1>{activeModule.title}</h1>
                {activeModule.description && <p>{activeModule.description}</p>}
              </header>

              <div className="module-activities">
                <h2>Activities</h2>
                <button type="button" className="activity-row" onClick={() => handleOpenLesson(activeModule)}>
                  <span className="ui-icon"><FileText size={21} aria-hidden="true" /></span>
                  <span className="activity-copy"><strong>Read the lesson</strong><small>Study the material and review its sources.</small></span>
                  <ArrowRight className="activity-arrow" size={19} aria-hidden="true" />
                </button>
                <button type="button" className="activity-row" onClick={() => handleOpenQuiz(activeModule)}>
                  <span className="ui-icon icon-quiz"><CheckSquare size={20} aria-hidden="true" /></span>
                  <span className="activity-copy"><strong>Take the quiz</strong><small>Check what you remember from this module.</small></span>
                  <ArrowRight className="activity-arrow" size={19} aria-hidden="true" />
                </button>
              </div>

              {/* Past attempts summary */}
              {pastAttempts.length > 0 && (
                <div className="mt-8 p-4 bg-white dark:bg-surface-800/80 rounded-xl border border-gray-200 dark:border-white/10">
                  <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2 flex items-center gap-1.5">
                    <BarChart2 className="w-4 h-4" /> Past Quiz Attempts
                  </p>
                  <div className="space-y-1.5">
                    {pastAttempts.slice(0, 3).map(a => (
                      <div key={a.id} className="flex justify-between text-sm text-gray-600">
                        <span>{new Date(a.attempted_at).toLocaleDateString()}</span>
                        <span className={`font-medium ${a.passed ? 'text-green-600' : 'text-red-500'}`}>
                          {a.score}/{a.total_questions} — {a.passed ? 'Passed' : 'Failed'}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* ============================================================ */}
          {/* VIEW: Lesson */}
          {/* ============================================================ */}
          {view === 'lesson' && (
            <div>
              <button
                onClick={() => { setView('curriculum'); focusActivity(); }}
                disabled={completingLesson || quizSubmitting}
                className="text-sm text-gray-500 hover:text-gray-900 dark:text-gray-400 dark:hover:text-white mb-8 flex items-center gap-1 transition-colors"
              >
                <ArrowLeft className="w-4 h-4" /> Back to Module
              </button>

              {lessonLoading && (
                <div className="flex flex-col items-center py-20">
                  <LoadingSpinner size="lg" text="Loading lesson…" />
                </div>
              )}

              {lessonError && !lessonLoading && (
                <div className="p-4 bg-red-50 border border-red-200 dark:bg-red-500/10 dark:border-red-500/30 text-red-800 dark:text-red-300 rounded-xl flex items-start gap-2">
                  <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
                  <div className="flex-1">
                    <p>{lessonError}</p>
                    <button
                      onClick={() => handleOpenLesson(activeModule)}
                      className="mt-3 px-4 py-2 bg-red-600 hover:bg-red-700 text-white text-sm font-medium rounded-lg transition-colors"
                    >
                      Retry
                    </button>
                  </div>
                </div>
              )}

              {lesson && !lessonLoading && (
                <>
                  {/* Lesson header */}
                  <div className="mb-8 pb-8 border-b border-gray-200 dark:border-white/10">
                    <h1 className="text-3xl font-extrabold text-gray-900 dark:text-white tracking-tight mb-3">
                      {lesson.title}
                    </h1>
                    {lesson.is_completed && (
                      <span className="inline-flex items-center gap-1.5 px-3 py-1 bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800 rounded-full text-xs font-semibold">
                        <CheckCircle className="w-3.5 h-3.5" /> Lesson completed
                      </span>
                    )}
                  </div>

                  {/* Main lesson content */}
                  <MarkdownWithCitations
                    key={lesson.id}
                    content={lesson.content_markdown}
                    citations={lesson.citations || []}
                  />

                  {/* Mermaid diagram */}
                  {lesson.mermaid_diagram && (
                    <div className="my-10">
                      <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">Concept Diagram</h3>
                      <Suspense fallback={<LoadingSpinner text="Loading diagram…" />}><MermaidDiagram chart={lesson.mermaid_diagram} /></Suspense>
                    </div>
                  )}

                  {/* Practical exercise */}
                  {lesson.practical_exercise && (
                    <div className="mt-10 p-6 bg-blue-50 border border-blue-200 dark:bg-blue-950/40 dark:border-blue-800 rounded-2xl">
                      <h3 className="text-base font-bold text-blue-900 dark:text-blue-300 flex items-center gap-2 mb-3">
                        <PlayCircle className="w-5 h-5" /> Practical Exercise
                      </h3>
                      <p className="text-blue-950 dark:text-blue-200 text-sm leading-relaxed">{lesson.practical_exercise}</p>
                    </div>
                  )}

                  {/* Citations reference list */}
                  {lesson.citations?.length > 0 && (
                    <div className="mt-12 pt-8 border-t border-gray-200 dark:border-white/10">
                      <h3 className="text-base font-semibold text-gray-900 dark:text-white mb-4">References</h3>
                      <ul className="space-y-3 text-sm text-gray-600 dark:text-gray-300">
                        {lesson.citations.map((cit) => (
                          <li key={cit.id} className="flex gap-2">
                            <span className="font-semibold text-gray-800 dark:text-gray-200 flex-shrink-0">[{cit.inline_ref_id}]</span>
                            <span>
                              {cit.claim_text && (
                                <span className="italic mr-1.5">"{cit.claim_text}"</span>
                              )}
                              {cit.source_url ? (
                                <a
                                  href={cit.source_url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="text-blue-600 dark:text-blue-400 hover:underline inline-flex items-center gap-1"
                                >
                                  {cit.source_title || cit.source_url}
                                  <ExternalLink className="w-3 h-3" />
                                </a>
                              ) : (
                                <span>{cit.source_title}</span>
                              )}
                            </span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Complete lesson + proceed to quiz */}
                  <div className="mt-12 flex flex-col sm:flex-row items-center justify-between gap-4 pt-8 border-t border-gray-200 dark:border-white/10">
                    {!lesson.is_completed ? (
                      <button
                        onClick={handleCompleteLesson}
                        disabled={completingLesson}
                        className="flex items-center gap-2 px-5 py-2.5 bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white font-medium rounded-xl transition-colors shadow-sm"
                      >
                        <CheckCircle className="w-4 h-4" />
                        {completingLesson ? 'Marking complete...' : 'Mark complete'}
                      </button>
                    ) : (
                      <span className="flex items-center gap-2 text-emerald-600 dark:text-emerald-400 text-sm font-semibold">
                        <CheckCircle className="w-4 h-4" /> Lesson completed
                      </span>
                    )}

                    <button
                      onClick={() => handleOpenQuiz(activeModule)}
                      disabled={completingLesson}
                      className="flex items-center gap-2 px-5 py-2.5 bg-brand-600 hover:bg-brand-500 text-white font-semibold rounded-xl transition-colors shadow-sm"
                    >
                      Take Quiz <ChevronRight className="w-4 h-4" />
                    </button>
                  </div>
                </>
              )}
            </div>
          )}

          {/* ============================================================ */}
          {/* VIEW: Quiz */}
          {/* ============================================================ */}
          {view === 'quiz' && (
            <div>
              <button
                onClick={() => { setView('curriculum'); focusActivity(); }}
                disabled={completingLesson || quizSubmitting}
                className="text-sm text-gray-500 hover:text-gray-900 dark:text-gray-400 dark:hover:text-white mb-8 flex items-center gap-1 transition-colors"
              >
                <ArrowLeft className="w-4 h-4" /> Back to Module
              </button>

              {quizLoading && (
                <div className="flex flex-col items-center py-20">
                  <LoadingSpinner size="lg" text="Loading quiz…" />
                </div>
              )}

              {quizError && !quizLoading && (
                <div className="p-4 bg-red-50 border border-red-200 dark:bg-red-500/10 dark:border-red-500/30 text-red-800 dark:text-red-300 rounded-xl flex items-start gap-2">
                  <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
                  <div className="flex-1">
                    <p>{quizError}</p>
                    <button
                      onClick={() => handleOpenQuiz(activeModule)}
                      className="mt-3 px-4 py-2 bg-red-600 hover:bg-red-700 text-white text-sm font-medium rounded-lg transition-colors"
                    >
                      Retry
                    </button>
                  </div>
                </div>
              )}

              {quiz && !quizLoading && (
                <div className="max-w-2xl mx-auto">
                  <h2 className="text-2xl font-bold text-gray-900 dark:text-white mb-2">Knowledge Check</h2>
                  <p className="text-sm text-gray-600 dark:text-gray-400 mb-8">Pass with 70% or higher to complete this module.</p>

                  {/* ---- Quiz result ---- */}
                  {quizResult ? (
                    <div>
                      {/* Score card */}
                      <div className={`rounded-2xl p-8 text-center mb-8 border ${
                        quizResult.passed
                          ? 'bg-emerald-50 border-emerald-200 dark:bg-emerald-950/40 dark:border-emerald-800'
                          : 'bg-orange-50 border-orange-200 dark:bg-orange-950/40 dark:border-orange-800'
                      }`}>
                        <div className={`inline-flex items-center justify-center w-20 h-20 rounded-full mb-4 ${
                          quizResult.passed ? 'bg-emerald-100 dark:bg-emerald-900/60' : 'bg-orange-100 dark:bg-orange-900/60'
                        }`}>
                          <span className={`text-2xl font-bold ${quizResult.passed ? 'text-emerald-800 dark:text-emerald-300' : 'text-orange-800 dark:text-orange-300'}`}>
                            {Math.round(quizResult.percentage)}%
                          </span>
                        </div>
                        <h3 className={`text-xl font-bold mb-1 ${quizResult.passed ? 'text-emerald-900 dark:text-emerald-200' : 'text-orange-900 dark:text-orange-200'}`}>
                          {quizResult.passed ? '✓ Passed!' : 'Not passed yet'}
                        </h3>
                        <p className="text-gray-600 dark:text-gray-300 text-sm mb-1">
                          {quizResult.correct_answers ?? quizResult.score} / {quizResult.total} correct
                        </p>
                        {quizResult.passed && (
                          <p className="text-emerald-700 dark:text-emerald-400 text-sm font-semibold">Module marked as complete.</p>
                        )}
                      </div>

                      {/* Per-question breakdown */}
                      <div className="space-y-4 mb-8">
                        <h4 className="text-base font-semibold text-gray-900 dark:text-white">Question Review</h4>
                        {quizResult.results.map((res, i) => (
                          <div
                            key={res.question_id}
                            className={`p-4 rounded-xl border ${
                              res.is_correct
                                ? 'bg-emerald-50 border-emerald-200 dark:bg-emerald-950/30 dark:border-emerald-800/50'
                                : 'bg-red-50 border-red-200 dark:bg-red-950/30 dark:border-red-800/50'
                            }`}
                          >
                            <div className="flex items-start gap-3">
                              <span className={`mt-0.5 flex-shrink-0 font-bold ${res.is_correct ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-600 dark:text-red-400'}`}>
                                {res.is_correct ? '✓' : '✗'}
                              </span>
                              <div>
                                <p className="text-sm font-medium text-gray-900 dark:text-white mb-1">
                                  Q{i + 1}: {res.question_text}
                                </p>
                                {res.explanation && (
                                  <p className="text-xs text-gray-600 dark:text-gray-300">{res.explanation}</p>
                                )}
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>

                      {/* Actions */}
                      <div className="flex flex-wrap gap-3">
                        {!quizResult.passed && (
                          <button
                            onClick={handleRetakeQuiz}
                            className="px-5 py-2.5 border border-gray-300 dark:border-white/20 text-gray-700 dark:text-gray-200 font-medium rounded-xl hover:bg-gray-100 dark:hover:bg-white/5 transition-colors"
                          >
                            Retake Quiz
                          </button>
                        )}
                        <button
                          onClick={() => {
                            if (quizResult.passed && nextModule) {
                              selectModule(nextModule);
                            } else {
                              setView('curriculum');
                              focusActivity();
                            }
                          }}
                          className="px-5 py-2.5 bg-gray-900 dark:bg-surface-700 hover:bg-gray-800 dark:hover:bg-surface-600 text-white font-medium rounded-xl transition-colors"
                        >
                          {quizResult.passed && nextModule ? 'Next module' : 'Back to module'}
                        </button>
                        {allComplete && (
                          <button
                            onClick={() => navigate(`/sessions/${sessionId}/review`)}
                            className="px-5 py-2.5 bg-emerald-600 text-white font-medium rounded-xl hover:bg-emerald-700 transition-colors flex items-center gap-2"
                          >
                            <Award className="w-4 h-4" /> Submit Review
                          </button>
                        )}
                      </div>
                    </div>
                  ) : (
                    /* ---- Quiz questions ---- */
                    <div>
                      <div className="space-y-8">
                        {quiz.questions.map((q, i) => (
                          <div key={q.id} className="bg-white dark:bg-surface-800 border border-gray-200 dark:border-white/10 rounded-2xl p-6 shadow-sm">
                            <p className="text-base font-medium text-gray-900 dark:text-white mb-5">
                              <span className="text-gray-400 dark:text-gray-500 mr-2">{i + 1}.</span>
                              {q.question_text}
                            </p>
                            <div className="space-y-3">
                              {q.options.map((opt) => {
                                const selected = quizAnswers[q.id] === opt.id;
                                return (
                                  <label
                                    key={opt.id}
                                    className={`flex items-center p-4 border rounded-xl cursor-pointer transition-colors select-none ${
                                      selected
                                        ? 'border-brand-500 bg-brand-50 dark:bg-brand-950/40 dark:border-brand-500'
                                        : 'border-gray-200 dark:border-white/10 hover:bg-gray-50 dark:hover:bg-surface-700/60'
                                    }`}
                                  >
                                    <input
                                      type="radio"
                                      name={`q-${q.id}`}
                                      checked={selected}
                                      onChange={() => handleQuizOptionSelect(q.id, opt.id)}
                                      className="w-4 h-4 text-brand-600 border-gray-300 focus:ring-brand-500"
                                    />
                                    <span className="ml-3 text-gray-800 dark:text-gray-200 text-sm font-medium">{opt.option_text}</span>
                                  </label>
                                );
                              })}
                            </div>
                          </div>
                        ))}
                      </div>

                      {/* Progress indicator */}
                      <p className="text-sm text-gray-500 dark:text-gray-400 mt-4 text-right">
                        {answeredCount} / {quiz.questions.length} answered
                      </p>

                      <div className="flex justify-end mt-6">
                        <button
                          onClick={handleQuizSubmit}
                          disabled={!allAnswered || quizSubmitting}
                          className="px-8 py-3 bg-brand-600 hover:bg-brand-700 disabled:opacity-50 disabled:cursor-not-allowed text-white font-medium rounded-xl transition-colors shadow-sm"
                        >
                          {quizSubmitting ? 'Submitting...' : 'Submit Answers'}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          </div>
        </section>
      </div>
    </div>
  );
};

export default LearnPage;
