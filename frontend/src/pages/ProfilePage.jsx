import React, { useState, useEffect } from 'react';
import { profileService } from '../services/profileService';
import { useAuth } from '../context/AuthContext';
import { LoadingSpinner } from '../components/LoadingSpinner';
import { AlertBanner } from '../components/AlertBanner';
import { Toast } from '../components/Toast';
import { AccountDetails } from '../components/AccountDetails';
import { User, Sparkles, Save, CheckCircle2, Target, GraduationCap, Brain, Sliders } from 'lucide-react';

export const ProfilePage = () => {
  const { user } = useAuth();
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [justSaved, setJustSaved] = useState(false);
  const [error, setError] = useState('');
  const [toastMessage, setToastMessage] = useState('');

  const [formData, setFormData] = useState({
    career_stage: 'EARLY_STUDENT',
    knowledge_level: 'BEGINNER',
    preferred_difficulty: 'BEGINNER',
    explanation_style: 'CONCEPTUAL',
    learning_goal: '',
  });

  useEffect(() => {
    const fetchProfile = async () => {
      try {
        setLoading(true);
        setError('');
        const data = await profileService.getLearnerProfile();
        setProfile(data);
        setFormData({
          career_stage: data.career_stage || 'EARLY_STUDENT',
          knowledge_level: data.knowledge_level || 'BEGINNER',
          preferred_difficulty: data.preferred_difficulty || 'BEGINNER',
          explanation_style: data.explanation_style || 'CONCEPTUAL',
          learning_goal: data.learning_goal || '',
        });
      } catch (err) {
        console.error(err);
        setError('Failed to fetch learner profile.');
      } finally {
        setLoading(false);
      }
    };

    fetchProfile();
  }, []);

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      setSaving(true);
      setError('');
      const updated = await profileService.updateLearnerProfile(formData);
      setProfile(updated);
      setJustSaved(true);
      setToastMessage('Learner profile & preferences updated successfully! 🎉');

      setTimeout(() => {
        setJustSaved(false);
      }, 3500);
    } catch (err) {
      console.error(err);
      setError('Failed to update learner profile.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="py-24 flex justify-center">
        <LoadingSpinner size="lg" text="Loading learner profile..." />
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-10">
      {/* Floating Toast Notification */}
      <Toast
        message={toastMessage}
        type="success"
        onClose={() => setToastMessage('')}
      />

      {/* Profile Header */}
      <div className="bg-white dark:bg-surface-800/80 border border-gray-200 dark:border-white/10 rounded-xl p-8 mb-8 shadow-sm">
        <div className="flex items-center gap-4 min-w-0">
          <div className="w-12 h-12 shrink-0 rounded-xl bg-brand-600 flex items-center justify-center text-white text-2xl font-bold">
            {user?.username?.[0]?.toUpperCase() || 'U'}
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-2xl font-extrabold text-gray-900 dark:text-white">{user?.username}</h1>
            </div>
            <p className="text-sm text-gray-600 dark:text-gray-400 mt-0.5 break-all">{user?.email}</p>
          </div>
        </div>
      </div>

      <AccountDetails key={user?.id} />
      <AlertBanner type="error" message={error} onClose={() => setError('')} />

      {/* Profile Settings Form */}
      <div className="bg-white dark:bg-surface-800/60 border border-gray-200 dark:border-white/10 rounded-xl p-8 shadow-sm">
        <div className="flex items-center space-x-3 pb-6 mb-6 border-b border-gray-200 dark:border-white/10">
          <div className="w-10 h-10 rounded-xl bg-brand-50 dark:bg-brand-500/10 text-brand-600 dark:text-brand-400 flex items-center justify-center border border-brand-200 dark:border-brand-500/20">
            <Sliders className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-gray-900 dark:text-white">Learning preferences</h2>
            <p className="text-xs text-gray-600 dark:text-gray-400">
              These persistent preferences will automatically guide future AI learning sessions.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
            <div>
              <label className="block text-xs font-semibold text-gray-700 dark:text-gray-300 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                <GraduationCap className="w-4 h-4 text-brand-600 dark:text-brand-400" />
                <span>Career Stage</span>
              </label>
              <select
                name="career_stage"
                value={formData.career_stage}
                onChange={handleChange}
                className="w-full px-4 py-3 bg-white dark:bg-white/5 border border-gray-300 dark:border-white/10 rounded-xl text-gray-900 dark:text-white text-sm focus:outline-none focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-colors"
              >
                <option value="EARLY_STUDENT" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Early-Year Student</option>
                <option value="FINAL_YEAR" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Final-Year Student</option>
                <option value="RECENT_GRAD" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Recent Graduate / Job Seeker</option>
                <option value="PROFESSIONAL" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Working Professional</option>
                <option value="CAREER_SWITCHER" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Career Switcher into Tech</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-700 dark:text-gray-300 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                <Brain className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
                <span>Knowledge Level</span>
              </label>
              <select
                name="knowledge_level"
                value={formData.knowledge_level}
                onChange={handleChange}
                className="w-full px-4 py-3 bg-white dark:bg-white/5 border border-gray-300 dark:border-white/10 rounded-xl text-gray-900 dark:text-white text-sm focus:outline-none focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-colors"
              >
                <option value="BEGINNER" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Beginner</option>
                <option value="INTERMEDIATE" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Intermediate</option>
                <option value="ADVANCED" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Advanced</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-700 dark:text-gray-300 uppercase tracking-wider mb-2">
                Preferred Difficulty
              </label>
              <select
                name="preferred_difficulty"
                value={formData.preferred_difficulty}
                onChange={handleChange}
                className="w-full px-4 py-3 bg-white dark:bg-white/5 border border-gray-300 dark:border-white/10 rounded-xl text-gray-900 dark:text-white text-sm focus:outline-none focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-colors"
              >
                <option value="BEGINNER" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Beginner / Gentle</option>
                <option value="INTERMEDIATE" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Intermediate / Balanced</option>
                <option value="ADVANCED" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Advanced / Rigorous</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-700 dark:text-gray-300 uppercase tracking-wider mb-2">
                Explanation Style
              </label>
              <select
                name="explanation_style"
                value={formData.explanation_style}
                onChange={handleChange}
                className="w-full px-4 py-3 bg-white dark:bg-white/5 border border-gray-300 dark:border-white/10 rounded-xl text-gray-900 dark:text-white text-sm focus:outline-none focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-colors"
              >
                <option value="CONCEPTUAL" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Conceptual & Principle-Driven</option>
                <option value="CODE_FIRST" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Code-First & Hands-On</option>
                <option value="VISUAL" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Visual & Diagram-Focused</option>
                <option value="ANALOGY" className="bg-white text-gray-900 dark:bg-surface-800 dark:text-white">Analogy & Real-World Metaphors</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-gray-700 dark:text-gray-300 uppercase tracking-wider mb-2 flex items-center gap-1.5">
              <Target className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
              <span>Primary Long-Term Learning or Career Goal</span>
            </label>
            <textarea
              name="learning_goal"
              rows={3}
              value={formData.learning_goal}
              onChange={handleChange}
              placeholder="e.g. Master backend architecture to transition from junior to senior engineer in 6 months..."
              className="w-full px-4 py-3 bg-white dark:bg-white/5 border border-gray-300 dark:border-white/10 rounded-xl text-gray-900 dark:text-white text-sm placeholder-gray-400 dark:placeholder-gray-500 focus:outline-none focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-colors resize-none"
            />
          </div>

          <div className="flex justify-end pt-4">
            <button
              type="submit"
              disabled={saving}
              className={`inline-flex items-center space-x-2 px-6 py-3 rounded-xl text-white text-sm font-semibold shadow-lg transition-all disabled:opacity-50 ${
                justSaved
                  ? 'bg-emerald-600 shadow-emerald-600/30'
                  : 'bg-brand-600 hover:bg-brand-700'
              }`}
            >
              {saving ? (
                <>
                  <div className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                  <span>Saving...</span>
                </>
              ) : justSaved ? (
                <>
                  <CheckCircle2 className="w-4 h-4" />
                  <span>✓ Profile Updated!</span>
                </>
              ) : (
                <>
                  <Save className="w-4 h-4" />
                  <span>Save Profile Changes</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
