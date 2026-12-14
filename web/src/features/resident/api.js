// API calls for the resident screens (Seat 3).
//
// Like discovery and staff: with no VITE_API_BASE_URL the screens use the
// sample data in fixtures.js, and writes stay in memory until reload. Set
// VITE_API_BASE_URL (e.g. in web/.env.local) to use the real API.
//
import { apiFetch } from '../../auth/session.js';
import { ApiError } from "./errors.js";
import * as fixtures from "./fixtures.js";

export { ApiError };

import { apiBase as API_URL } from '../../apiBase.js';
export const usesDemoData = !API_URL;
const USE_FIXTURES = usesDemoData;

function authHeaders() {
  if (!import.meta.env.DEV) return {};
  const devUser = safeGet("opengym_dev_user_id");
  return devUser ? { "X-Dev-User-Id": devUser } : {};
}

function safeGet(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

async function request(path, { method = "GET", body } = {}) {
  const response = await apiFetch(path, {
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
  return response.status === 204 ? null : response.json();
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

// `limit` keeps only the newest reviews; leave it out for all of them.
export function getReviews(gymId, { limit, resident = false } = {}) {
  if (USE_FIXTURES) return fixtures.getReviews(gymId).then((rows) => (limit ? rows.slice(0, limit) : rows));
  if (resident) return request(`/api/me/gyms/${gymId}/reviews`);
  return request(`/api/gyms/${gymId}/reviews` + (limit ? `?limit=${limit}` : ""));
}

export function postReview(gymId, { rating, comment, photo_url = null }) {
  const body = { rating, comment, photo_url };
  return USE_FIXTURES
    ? fixtures.postReview(gymId, body)
    : request(`/api/gyms/${gymId}/reviews`, { method: "POST", body });
}

// Only the resident who wrote a review can change or delete it; the API
// answers 404 for anyone else's.
export function updateReview(reviewId, { rating, comment, photo_url = null }) {
  const body = { rating, comment, photo_url };
  return USE_FIXTURES
    ? fixtures.updateReview(reviewId, body)
    : request(`/api/reviews/${reviewId}`, { method: "PUT", body });
}

export function deleteReview(reviewId) {
  return USE_FIXTURES
    ? fixtures.deleteReview(reviewId)
    : request(`/api/reviews/${reviewId}`, { method: "DELETE" });
}

export function postMaintenanceRequest({ gym_id, equipment_type_id, description, photo_url = null }) {
  const body = { gym_id, equipment_type_id, description, photo_url };
  return USE_FIXTURES
    ? fixtures.postMaintenanceRequest(body)
    : request("/api/maintenance-requests", { method: "POST", body });
}

// Only the resident who sent an open report can withdraw it: 404 for anyone
// else's, 409 once it is resolved or already withdrawn.
export function withdrawMaintenanceRequest(requestId) {
  return USE_FIXTURES
    ? fixtures.withdrawMaintenanceRequest(requestId)
    : request(`/api/maintenance-requests/${requestId}/withdraw`, { method: "POST" });
}

export function getMyMaintenanceRequests() {
  return USE_FIXTURES
    ? fixtures.getMyMaintenanceRequests()
    : request("/api/me/maintenance-requests");
}
