import axios from "axios";

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
const api = axios.create({ baseURL: API_BASE_URL });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("token");

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

export function clearSession() {
  for (const key of ["token", "username", "role"]) localStorage.removeItem(key);
}

export function saveSession({ access_token, user }) {
  localStorage.setItem("token", access_token);
  localStorage.setItem("username", user.name);
  localStorage.setItem("role", user.role);
}

api.interceptors.response.use(undefined, (error) => {
  if (error.response?.status === 401 && !error.config.url.startsWith("/api/auth/")) {
    clearSession();
    window.location.replace("/login");
  }
  return Promise.reject(error);
});

export default api;
