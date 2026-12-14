import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

let pendingRefresh;
let lastRotation;

async function renewSession(refreshToken, expiredAccessToken) {
  try {
    if (!refreshToken) throw new Error('Refresh token missing');

    const { data } = await axios.post('/api/auth/refresh/', { refresh: refreshToken });
    if (!data.access) throw new Error('Refresh response is missing an access token');
    if (localStorage.getItem('refresh_token') !== refreshToken) {
      throw new Error('Session changed during token refresh');
    }

    localStorage.setItem('access_token', data.access);
    if (data.refresh) localStorage.setItem('refresh_token', data.refresh);
    lastRotation = { previous: expiredAccessToken, current: data.access };
    return data.access;
  } catch (error) {
    if (
      localStorage.getItem('access_token') === expiredAccessToken &&
      localStorage.getItem('refresh_token') === refreshToken
    ) {
      localStorage.removeItem('access_token');
      localStorage.removeItem('refresh_token');
      localStorage.removeItem('user');
      window.location.href = '/login';
    }
    throw error;
  }
}

// Request interceptor: attach JWT access token if available
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('access_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor: handle token refresh on 401
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    if (
      error.response?.status !== 401 ||
      !originalRequest ||
      originalRequest._retry ||
      originalRequest.url?.includes('/auth/login/')
    ) {
      throw error;
    }

    originalRequest._retry = true;
    const accessToken = localStorage.getItem('access_token');
    const refreshToken = localStorage.getItem('refresh_token');
    // A slow 401 can arrive after another request has already rotated the token.
    if (accessToken && originalRequest.headers.Authorization !== `Bearer ${accessToken}`) {
      if (
        lastRotation?.current === accessToken &&
        originalRequest.headers.Authorization === `Bearer ${lastRotation.previous}`
      ) {
        return api(originalRequest);
      }
      throw error;
    }

    if (!pendingRefresh || pendingRefresh.token !== refreshToken) {
      const refresh = { token: refreshToken };
      refresh.promise = renewSession(refreshToken, accessToken).finally(() => {
        if (pendingRefresh === refresh) pendingRefresh = undefined;
      });
      pendingRefresh = refresh;
    }
    const newAccessToken = await pendingRefresh.promise;
    if (localStorage.getItem('access_token') !== newAccessToken) throw error;
    return api(originalRequest);
  }
);

export default api;
