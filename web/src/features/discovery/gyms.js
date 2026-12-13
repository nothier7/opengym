import fixtures from './gyms.json';

import { apiBase } from '../../apiBase.js';
export const usesDemoData = !apiBase;

async function readJson(path, signal) {
  const url = new URL(path, apiBase);
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.json();
}

// Kilometres between two points (haversine). Matches the API's SQL, so demo
// data sorts the same way as the live database.
function distanceKm(from, gym) {
  const rad = (degrees) => (degrees * Math.PI) / 180;
  const a = Math.sin(rad(gym.latitude - from.lat) / 2) ** 2
    + Math.cos(rad(from.lat)) * Math.cos(rad(gym.latitude))
    * Math.sin(rad(gym.longitude - from.lng) / 2) ** 2;
  return Math.round(6371 * 2 * Math.asin(Math.sqrt(a)) * 10) / 10;
}

const inService = (gym) => gym.equipment.filter((item) => item.quantity > 0);

/**
 * Gyms, optionally filtered and sorted nearest first.
 * filters: { equipmentTypeId?, category?, near?: { lat, lng } }
 * With `near`, each gym has `distance_km`.
 */
export async function listGyms(filters = {}, signal) {
  const { equipmentTypeId, category, near } = filters;
  if (!usesDemoData) {
    const params = new URLSearchParams();
    if (equipmentTypeId) params.set('equipment_type_id', equipmentTypeId);
    if (category) params.set('category', category);
    if (near) {
      params.set('lat', near.lat.toFixed(5));
      params.set('lng', near.lng.toFixed(5));
    }
    const query = params.toString();
    return readJson('/api/gyms' + (query ? '?' + query : ''), signal);
  }

  let gyms = fixtures.filter((gym) => inService(gym).some((item) =>
    (!equipmentTypeId || item.equipment_type_id === Number(equipmentTypeId))
    && (!category || item.category.toLowerCase() === category.toLowerCase())));
  gyms = gyms.map(({ gym_id, name, address, latitude, longitude, average_rating, review_count }) => ({
    gym_id, name, address, latitude, longitude, average_rating, review_count,
    ...(near ? { distance_km: distanceKm(near, { latitude, longitude }) } : {}),
  }));
  return near
    ? gyms.sort((a, b) => a.distance_km - b.distance_km || a.gym_id - b.gym_id)
    : gyms.sort((a, b) => a.name.localeCompare(b.name) || a.gym_id - b.gym_id);
}

/** Equipment types in service somewhere, for the filter: { equipment_type_id, name, category } */
export async function listEquipmentTypes(signal) {
  if (!usesDemoData) return readJson('/api/equipment-types', signal);
  const types = new Map();
  for (const gym of fixtures) {
    for (const { equipment_type_id, name, category } of inService(gym)) {
      types.set(equipment_type_id, { equipment_type_id, name, category });
    }
  }
  return [...types.values()].sort((a, b) =>
    a.category.localeCompare(b.category) || a.name.localeCompare(b.name));
}

export async function getGym(gymId, signal) {
  if (!usesDemoData) return readJson(`/api/gyms/${gymId}`, signal);

  const gym = fixtures.find((item) => item.gym_id === gymId);
  if (!gym) throw new Error('Gym not found');
  return gym;
}
