import fixtures from './gyms.json';

const apiBase = import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '');
export const usesDemoData = !apiBase;

async function readJson(path, signal) {
  const url = new URL(path, apiBase);
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.json();
}

export async function listGyms(signal) {
  if (!usesDemoData) return readJson('/api/gyms', signal);

  return fixtures.map(({ gym_id, name, address, latitude, longitude }) => ({
    gym_id, name, address, latitude, longitude,
  }));
}

export async function getGym(gymId, signal) {
  if (!usesDemoData) return readJson(`/api/gyms/${gymId}`, signal);

  const gym = fixtures.find((item) => item.gym_id === gymId);
  if (!gym) throw new Error('Gym not found');
  return gym;
}
