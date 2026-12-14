import api from './api';

export const profileService = {
  async getStudyProgress() {
    const response = await api.get('/profile/progress/');
    return response.data;
  },

  async generateStudySummary() {
    const response = await api.post('/profile/study-summary/');
    return response.data;
  },

  async getLearnerProfile() {
    const response = await api.get('/profile/learner/');
    return response.data;
  },

  async updateLearnerProfile(data) {
    const response = await api.patch('/profile/learner/', data);
    return response.data;
  },
};
