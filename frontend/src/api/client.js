export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export const CUSTOMER_SITE_URL =
  import.meta.env.VITE_CUSTOMER_SITE_URL || "http://localhost:5500";

const TOKEN_KEY = "flyrank_jwt_token";

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 204) {
    return null;
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.detail || `Request failed (${res.status})`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

export const api = {
  register: (payload) =>
    request("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  login: (payload) =>
    request("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  me: () => request("/api/v1/auth/me"),

  listWidgets: () => request("/api/v1/widgets"),
  createWidget: (payload) =>
    request("/api/v1/widgets", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateWidget: (id, payload) =>
    request(`/api/v1/widgets/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteWidget: (id) =>
    request(`/api/v1/widgets/${id}`, { method: "DELETE" }),
  getSnippet: (id) => request(`/api/v1/widgets/${id}/snippet`),

  getSummary: () => request("/api/v1/dashboard/summary"),
  getAnalytics: (days = 14) =>
    request(`/api/v1/dashboard/analytics?days=${days}`),

  listSubmissions: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
    });
    return request(`/api/v1/submissions?${qs.toString()}`);
  },
  deleteSubmission: (id) =>
    request(`/api/v1/submissions/${id}`, { method: "DELETE" }),

  listJobs: () => request("/api/v1/jobs"),
  retryJob: (id) => request(`/api/v1/jobs/${id}/retry`, { method: "POST" }),

  getProviders: () => request("/api/v1/system/providers"),
  updateProviders: (payload) =>
    request("/api/v1/system/providers", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
