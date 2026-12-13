import { apiBase } from '../apiBase.js';
import { setAuthToken as residentToken } from '../features/resident/api.js';
import { setAuthToken as staffToken } from '../features/staff/staffApi.js';

export function setSession(token) {
  residentToken(token);
  staffToken(token);
  if (token) sessionStorage.setItem('og.session', token);
  else sessionStorage.removeItem('og.session');
}

export async function request(path, body) {
  const token = sessionStorage.getItem('og.session');
  const response = await fetch(apiBase + '/api' + path, {
    method: body ? 'POST' : 'GET',
    headers: {
      ...(token ? { Authorization: 'Bearer ' + token } : {}),
      ...(body ? { 'Content-Type': 'application/json' } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (path === '/staff/revenue' && response.status === 404) return null;
  if (!response.ok) {
    if (response.status === 401 && !body) {
      setSession(null);
      window.location.hash = '/login';
    }
    throw new Error(response.status === 401 ? 'Check your email and password.' : 'Unable to load data. Try again.');
  }
  return path.endsWith('.csv') ? response.blob() : response.json();
}
