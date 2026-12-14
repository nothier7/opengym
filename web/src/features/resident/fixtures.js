// In-memory stand-ins that mirror db/seeds/demo_seed.sql and the API's JSON.
// Used when VITE_API_BASE_URL is not set.

import { ApiError } from "./errors.js";

const ME = 1; // Maya Brooks, resident

const gyms = {
  1: {
    gym_id: 1,
    name: "Hunter's Point South Park Fitness Area",
    address: "Center Blvd between 50 Ave and 2 St, Long Island City, NY 11101",
    latitude: 40.74263,
    longitude: -73.960814,
    accessibility_info: "Waterfront park with a paved route to the fitness area.",
    equipment: [
      { equipment_type_id: 2, name: "Parallel bars", quantity: 1, condition_status: "fair" },
      { equipment_type_id: 1, name: "Pull-up bars", quantity: 2, condition_status: "good" },
      { equipment_type_id: 3, name: "Sit-up bench", quantity: 1, condition_status: "good" },
    ],
  },
  2: {
    gym_id: 2,
    name: "Prospect Park Fitness Area",
    address: "65 Prospect Park Road, Troy, NY",
    latitude: 42.7279,
    longitude: -73.684,
    accessibility_info: "Paved path to the fitness area; benches are nearby.",
    equipment: [
      { equipment_type_id: 2, name: "Parallel bars", quantity: 1, condition_status: "good" },
      { equipment_type_id: 1, name: "Pull-up bars", quantity: 2, condition_status: "good" },
    ],
  },
};

const reviews = [
  {
    review_id: 1, gym_id: 1, user_id: 1, rating: 4, reviewer_name: "Maya B.",
    comment: "Good bars and enough room to move around. The parallel bars could use a wipe-down.",
    created_at: "2026-11-21T14:15:00Z",
  },
  {
    review_id: 2, gym_id: 2, user_id: 2, rating: 3, reviewer_name: "Evan R.",
    comment: "Easy to get to from the path. The pull-up bars are solid.",
    created_at: "2026-11-22T21:40:00Z",
  },
];

const requests = [
  {
    request_id: 1, user_id: 1, gym_id: 1, equipment_type_id: 2,
    description: "The left parallel bar moves when you put weight on it.",
    status: "open", created_at: "2026-11-23T16:20:00Z", resolved_at: null,
    withdrawn_at: null, photo_url: null,
  },
  {
    request_id: 3, user_id: 1, gym_id: 1, equipment_type_id: 1,
    description: "Grip tape is peeling on the lower bar.",
    status: "resolved", created_at: "2026-11-10T13:00:00Z", resolved_at: "2026-11-12T15:30:00Z",
    withdrawn_at: null, photo_url: null,
  },
];

const delay = (value) => new Promise((resolve) => setTimeout(() => resolve(structuredClone(value)), 150));
const strip = ({ gym_id, ...rest }) => rest;

function withNames(r) {
  const gym = gyms[r.gym_id];
  const eq = gym.equipment.find((e) => e.equipment_type_id === r.equipment_type_id);
  const { user_id, ...rest } = r;
  return { ...rest, gym_name: gym.name, equipment_name: eq.name };
}

export function getGym(gymId) {
  if (!gyms[gymId]) return Promise.reject(new ApiError(404, `Gym ${gymId} was not found.`));
  return delay(gyms[gymId]);
}

export function getReviews(gymId) {
  if (!gyms[gymId]) return Promise.reject(new ApiError(404, `Gym ${gymId} was not found.`));
  const rows = reviews
    .filter((r) => r.gym_id === Number(gymId))
    .sort((a, b) => b.created_at.localeCompare(a.created_at))
    .map(strip);
  return delay(rows);
}

export function postReview(gymId, { rating, comment, photo_url = null }) {
  const row = {
    review_id: Math.max(...reviews.map((r) => r.review_id)) + 1,
    gym_id: Number(gymId), user_id: ME, rating, comment: comment.trim(),
    photo_url: photo_url?.trim() || null,
    reviewer_name: "Maya B.", created_at: new Date().toISOString(), updated_at: null,
  };
  if (reviews.some((r) => r.gym_id === row.gym_id && r.user_id === ME)) {
    return Promise.reject(new ApiError(409, "You already reviewed this gym. Edit your existing review instead."));
  }
  reviews.push(row);
  return delay(strip(row));
}

const NOT_MINE = () => Promise.reject(new ApiError(404, "That review was not found among your reviews."));

export function updateReview(reviewId, { rating, comment, photo_url = null }) {
  const row = reviews.find((r) => r.review_id === reviewId && r.user_id === ME);
  if (!row) return NOT_MINE();
  Object.assign(row, {
    rating, comment: comment.trim(), photo_url: photo_url?.trim() || null, updated_at: new Date().toISOString(),
  });
  return delay(strip(row));
}

export function deleteReview(reviewId) {
  const index = reviews.findIndex((r) => r.review_id === reviewId && r.user_id === ME);
  if (index < 0) return NOT_MINE();
  reviews.splice(index, 1);
  return delay(null);
}

export function postMaintenanceRequest({ gym_id, equipment_type_id, description, photo_url = null }) {
  const gym = gyms[gym_id];
  if (!gym) return Promise.reject(new ApiError(404, `Gym ${gym_id} was not found.`));
  if (!gym.equipment.some((e) => e.equipment_type_id === equipment_type_id)) {
    return Promise.reject(new ApiError(422, "That equipment isn't listed at this gym."));
  }
  const row = {
    request_id: Math.max(...requests.map((r) => r.request_id)) + 1,
    user_id: ME, gym_id, equipment_type_id, description: description.trim(),
    status: "open", created_at: new Date().toISOString(), resolved_at: null,
    withdrawn_at: null, photo_url: photo_url?.trim() || null,
  };
  requests.push(row);
  return delay(withNames(row));
}

export function withdrawMaintenanceRequest(requestId) {
  const row = requests.find((r) => r.request_id === requestId && r.user_id === ME);
  if (!row) return Promise.reject(new ApiError(404, "That report was not found among your reports."));
  if (row.status !== "open") return Promise.reject(new ApiError(409, `This report is already ${row.status}.`));
  Object.assign(row, { status: "withdrawn", withdrawn_at: new Date().toISOString() });
  return delay(withNames(row));
}

export function getMyMaintenanceRequests() {
  const rows = requests
    .filter((r) => r.user_id === ME)
    .sort((a, b) => b.created_at.localeCompare(a.created_at))
    .map(withNames);
  return delay(rows);
}
