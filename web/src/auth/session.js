import { apiBase } from '../apiBase.js';

export function setSession(token) {
  if (token) sessionStorage.setItem('og.session', token);
  else sessionStorage.removeItem('og.session');
}

// All three feature clients share the current tab's login. A late 401 from
// a previous account must never sign out a user who has since signed in.
export async function apiFetch(path, options = {}) {
  const headers = new Headers(options.headers);
  const token = path.startsWith('/api/auth/') ? null : sessionStorage.getItem('og.session');
  if (token) headers.set('Authorization', 'Bearer ' + token);
  const response = await fetch(apiBase + path, { ...options, headers });
  if (response.status === 401 && token && sessionStorage.getItem('og.session') === token) {
    setSession(null);
    window.dispatchEvent(new Event('opengym:expired'));
  }
  return response;
}

export async function request(path, body, method = body ? 'POST' : 'GET') {
  const response = await apiFetch('/api' + path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const error = new Error(response.status === 401 ? 'Check your email and password.' : 'Unable to load data. Try again.');
    error.status = response.status;
    error.detail = (await response.json().catch(() => ({}))).detail;
    throw error;
  }
  return response.json();
}
