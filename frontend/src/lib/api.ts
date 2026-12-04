import axios from "axios";

const baseURL = import.meta.env.VITE_API_URL || "/api";

export const api = axios.create({ baseURL });

// Signed-out pages: a 401 here is an answer to show, not a reason to redirect.
const PUBLIC_PATHS = ["/login", "/register", "/verify-email", "/forgot-password", "/reset-password", "/terms", "/privacy"];

/** The API's message for a failed request (FastAPI sends `detail`), or `fallback`. */
export function errorMessage(e: any, fallback: string): string {
  const d = e?.response?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d) && d[0]?.msg) return String(d[0].msg).replace(/^Value error, /, "");
  if (e?.response?.status === 429) return "Too many attempts. Please wait a little and try again.";
  return fallback;
}

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("auth_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem("auth_token");
      localStorage.removeItem("auth_user");
      if (!PUBLIC_PATHS.some((p) => location.pathname.startsWith(p))) {
        location.href = "/login";
      }
    }
    return Promise.reject(err);
  }
);
