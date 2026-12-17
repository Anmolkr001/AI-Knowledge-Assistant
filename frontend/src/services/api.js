import axios from 'axios';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api';

const TOKEN_STORAGE_KEY = 'aka_access_token';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const requestUrl = error.config?.url || '';
    if (
      error.response?.status === 401 &&
      !requestUrl.includes('/auth/login') &&
      !requestUrl.includes('/auth/register')
    ) {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }

    const detail = error.response?.data?.detail;
    let message =
      error.response?.data?.error ||
      error.message ||
      'Unable to reach the backend server.';

    if (typeof detail === 'string') {
      message = detail;
    } else if (Array.isArray(detail) && detail.length > 0) {
      message = detail.map((item) => item.msg || JSON.stringify(item)).join('; ');
    }

    return Promise.reject({
      message,
      status: error.response?.status || null,
      raw: error,
    });
  }
);

export { API_BASE_URL, TOKEN_STORAGE_KEY };
export default api;
