import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "https://unmasking-fake-careers-ai.onrender.com";

export const TOKEN_STORAGE_KEY = "ufc_access_token";
export const USER_STORAGE_KEY = "ufc_user";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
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
    if (error?.response?.status === 401 && !error?.config?.url?.includes("/auth/login")) {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
      localStorage.removeItem(USER_STORAGE_KEY);
    }
    return Promise.reject(error);
  }
);

export function getApiErrorMessage(err, fallback = "Something went wrong. Please try again.") {
  const detail = err?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((d) => d.msg || String(d)).join("; ");
  }
  if (err?.code === "ERR_NETWORK") {
    return "Cannot reach the FastAPI backend at http://127.0.0.1:8000. Make sure the server is running.";
  }
  return err?.message || fallback;
}

export default api;
