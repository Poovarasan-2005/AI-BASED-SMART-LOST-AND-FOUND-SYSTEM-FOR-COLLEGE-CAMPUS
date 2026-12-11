const API_BASE = "";

let authToken = localStorage.getItem("campusfind_token") || "";

export function setAuthToken(token) {
  authToken = token || "";
  if (authToken) {
    localStorage.setItem("campusfind_token", authToken);
  } else {
    localStorage.removeItem("campusfind_token");
  }
}

export function getAuthToken() {
  return authToken;
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (authToken) {
    headers.set("Authorization", `Bearer ${authToken}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  getMeta: () => request("/api/meta"),
  getAnalytics: () => request("/api/analytics"),
  listItems: (params = {}) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "" && v !== "all" && v !== "All") {
        sp.set(k, v);
      }
    });
    const qs = sp.toString();
    return request(`/api/items${qs ? `?${qs}` : ""}`);
  },
  getItem: (id) => request(`/api/items/${id}`),
  createItem: (formData) =>
    request("/api/items", {
      method: "POST",
      body: formData,
    }),
  updateItemStatus: (id, status) =>
    request(`/api/items/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  deleteItem: (id) =>
    request(`/api/items/${id}`, {
      method: "DELETE",
    }),
  triggerMatch: (id) =>
    request(`/api/items/${id}/match`, {
      method: "POST",
    }),
  listMatches: () => request("/api/matches"),
  confirmMatch: (id) => request(`/api/matches/${id}/confirm`, { method: "POST" }),
  dismissMatch: (id) => request(`/api/matches/${id}/dismiss`, { method: "POST" }),
  listClaims: () => request("/api/claims"),
  createClaim: (payload) =>
    request("/api/claims", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  decideClaim: (id, payload) =>
    request(`/api/claims/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  demoSwitch: (role) =>
    request("/api/auth/demo-switch", {
      method: "POST",
      body: JSON.stringify({ role }),
    }),
  login: (payload) =>
    request("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  register: (payload) =>
    request("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  me: () => request("/api/auth/me"),
};
