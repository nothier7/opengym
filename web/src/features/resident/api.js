// API calls for the resident screens (Seat 3).
//
// Like discovery and staff: with no VITE_API_BASE_URL the screens use the
// sample data in fixtures.js, and writes stay in memory until reload. Set
// VITE_API_BASE_URL (e.g. in web/.env.local) to use the real API.
//
// Auth: until Seat 5's sign-in lands, authHeaders() sends the token set with
// setAuthToken() (or stored in localStorage), and in dev builds an
// X-Dev-User-Id test user. Seat 5 can call setAuthToken() after sign-in.

import { ApiError } from "./errors.js";
import * as fixtures from "./fixtures.js";

export { ApiError };

import { apiBase as API_URL } from '../../apiBase.js';
export const usesDemoData = !API_URL;
const USE_FIXTURES = usesDemoData;

let authToken = null;
export function setAuthToken(token) {
  authToken = token;
}

export function authHeaders() {
  const headers = {};
  const token = authToken ?? (import.meta.env.DEV ? safeGet("opengym_token") : null);
  if (token) headers.Authorization = `Bearer ${token}`;
  const devUser = safeGet("opengym_dev_user_id");
  if (import.meta.env.DEV && devUser) headers["X-Dev-User-Id"] = devUser;
  return headers;
}

function safeGet(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

async function request(path, { method = "GET", body } = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    method,
    headers: {
      ...(body ? { "Content-Type": "application/json" } : {}),
      ...authHeaders(),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    throw new ApiError(response.status, await errorMessage(response));
  }
  return response.json();
}

async function errorMessage(response) {
  if (response.status === 401) return "Sign in to do this.";
  if (response.status === 403) return "Only resident accounts can do this.";
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
    // FastAPI validation errors: [{ loc, msg }, ...]
    if (Array.isArray(data.detail) && data.detail[0]?.msg) {
      return data.detail[0].msg.replace(/^Value error, /, "");
    }
  } catch {
    /* fall through */
  }
  return "Something went wrong. Try again.";
}

export function getGym(gymId) {
  // Seat 2's route; used for the report form's equipment list.
  return USE_FIXTURES ? fixtures.getGym(gymId) : request(`/api/gyms/${gymId}`);
}

export function getReviews(gymId) {
  return USE_FIXTURES ? fixtures.getReviews(gymId) : request(`/api/gyms/${gymId}/reviews`);
}

export function postReview(gymId, { rating, comment }) {
  return USE_FIXTURES
    ? fixtures.postReview(gymId, { rating, comment })
    : request(`/api/gyms/${gymId}/reviews`, { method: "POST", body: { rating, comment } });
}

export function postMaintenanceRequest({ gym_id, equipment_type_id, description }) {
  const body = { gym_id, equipment_type_id, description };
  return USE_FIXTURES
    ? fixtures.postMaintenanceRequest(body)
    : request("/api/maintenance-requests", { method: "POST", body });
}

export function getMyMaintenanceRequests() {
  return USE_FIXTURES
    ? fixtures.getMyMaintenanceRequests()
    : request("/api/me/maintenance-requests");
}
