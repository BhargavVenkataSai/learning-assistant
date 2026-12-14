import api from './api';

export const sessionService = {
  // -------------------------------------------------------------------------
  // Sessions
  // -------------------------------------------------------------------------
  async getSessions(page = 1) {
    const response = await api.get(`/learning-sessions/?page=${page}`);
    return response.data;
  },

  async getSession(id) {
    const response = await api.get(`/learning-sessions/${id}/`);
    return response.data;
  },

  async createSession(topic, objective = '') {
    const response = await api.post('/learning-sessions/', { topic, objective });
    return response.data;
  },

  async deleteSession(id) {
    await api.delete(`/learning-sessions/${id}/`);
  },

  // -------------------------------------------------------------------------
  // Survey
  // -------------------------------------------------------------------------
  async getSurvey(sessionId) {
    const response = await api.get(`/learning-sessions/${sessionId}/survey/`);
    return response.data;
  },

  async submitSurvey(sessionId, answers) {
    const response = await api.post(`/learning-sessions/${sessionId}/survey/submit/`, { answers });
    return response.data;
  },

  // -------------------------------------------------------------------------
  // Phase 8.1: Research pipeline
  // -------------------------------------------------------------------------

  /** POST — generate AI research plan from survey answers */
  async generateResearchPlan(sessionId) {
    const response = await api.post(`/learning-sessions/${sessionId}/research/plan/`);
    return response.data;
  },

  /** GET — retrieve existing research plan */
  async getResearchPlan(sessionId) {
    const response = await api.get(`/learning-sessions/${sessionId}/research/plan/detail/`);
    return response.data;
  },

  /** POST — run multi-source research (Wikipedia, arXiv, Apify) */
  async startResearch(sessionId) {
    const response = await api.post(`/learning-sessions/${sessionId}/research/`);
    return response.data;
  },

  /** GET — list persisted research sources */
  async getResearchSources(sessionId) {
    const response = await api.get(`/learning-sessions/${sessionId}/research/sources/`);
    return response.data;
  },

  // -------------------------------------------------------------------------
  // Phase 8.2: Learning plan
  // -------------------------------------------------------------------------
  async generatePlan(sessionId, { force = false } = {}) {
    const response = await api.post(
      `/learning-sessions/${sessionId}/plan/generate/${force ? '?force=true' : ''}`
    );
    return response.data;
  },

  async getPlan(sessionId) {
    const response = await api.get(`/learning-sessions/${sessionId}/plan/`);
    return response.data;
  },

  // -------------------------------------------------------------------------
  // Phase 8.3: Progress
  // -------------------------------------------------------------------------
  async getProgress(sessionId) {
    const response = await api.get(`/learning-sessions/${sessionId}/progress/`);
    return response.data;
  },

  // -------------------------------------------------------------------------
  // Phase 8: Lessons
  // -------------------------------------------------------------------------
  async generateLesson(moduleId, { force = false } = {}) {
    const response = await api.post(
      `/modules/${moduleId}/lesson/generate/${force ? '?force=true' : ''}`
    );
    return response.data;
  },

  async getLesson(moduleId) {
    const response = await api.get(`/modules/${moduleId}/lesson/`);
    return response.data;
  },

  /** POST — mark a lesson as completed */
  async completeLesson(lessonId) {
    const response = await api.post(`/lessons/${lessonId}/complete/`);
    return response.data;
  },

  /** POST — mark a module as completed (after passing quiz) */
  async completeModule(moduleId) {
    const response = await api.post(`/modules/${moduleId}/complete/`);
    return response.data;
  },

  // -------------------------------------------------------------------------
  // Phase 9: Quizzes
  // -------------------------------------------------------------------------
  async generateQuiz(moduleId, { force = false } = {}) {
    const response = await api.post(
      `/modules/${moduleId}/quiz/generate/${force ? '?force=true' : ''}`
    );
    return response.data;
  },

  async getQuiz(moduleId) {
    const response = await api.get(`/modules/${moduleId}/quiz/`);
    return response.data;
  },

  /**
   * Submit quiz answers using option IDs (not array indexes).
   * answers: [{ question_id: uuid, option_id: uuid }, ...]
   */
  async submitQuiz(moduleId, answers) {
    const response = await api.post(`/modules/${moduleId}/quiz/submit/`, { answers });
    return response.data;
  },

  /** GET — list past quiz attempts for a module */
  async getQuizAttempts(moduleId) {
    const response = await api.get(`/modules/${moduleId}/quiz/attempts/`);
    return response.data;
  },

  // -------------------------------------------------------------------------
  // Phase 10: Post-learning feedback
  // -------------------------------------------------------------------------
  async getFeedback(sessionId) {
    const response = await api.get(`/learning-sessions/${sessionId}/feedback/`);
    return response.data;
  },

  async submitFeedback(sessionId, payload) {
    const response = await api.post(`/learning-sessions/${sessionId}/feedback/`, payload);
    return response.data;
  },

  async updateFeedback(sessionId, payload) {
    const response = await api.patch(`/learning-sessions/${sessionId}/feedback/`, payload);
    return response.data;
  },
};
