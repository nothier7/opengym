import { apiBase } from '../apiBase.js';

const KEY = 'og.session';

// Where the session token lives:
// - Normally in sessionStorage, so each tab holds its own account (the demo
//   runs Maya, Evan and Sam side by side) and closing the browser signs out.
// - With "Keep me signed in", in localStorage, shared by every tab on this
//   device that hasn't signed in on its own, and kept across restarts.
// An empty string in sessionStorage means this tab signed out, so it doesn't
// fall back to a session kept for the device.
function read(storage) {
  try {
    return storage.getItem(KEY);
  } catch {
    return null;
  }
}

export function getSession() {
  const own = read(sessionStorage);
  return own !== null ? own || null : read(localStorage);
}

// True when this tab is using the session kept for the device.
export function isRemembered() {
  return read(sessionStorage) === null && read(localStorage) !== null;
}

// Stores a new token, by default in the same place as the current one, so a
// password change keeps the kind of session. A null token signs this tab out,
// and also forgets the device's kept session if this tab was using it.
export function setSession(token, remember = isRemembered()) {
  try {
    if (token && remember) {
      localStorage.setItem(KEY, token);
      sessionStorage.removeItem(KEY);
    } else if (token) {
      sessionStorage.setItem(KEY, token);
    } else {
      if (isRemembered()) localStorage.removeItem(KEY);
      sessionStorage.setItem(KEY, '');
    }
  } catch {
    /* Storage unavailable: the session lasts until the page reloads. */
  }
}

// Fires when another tab changes the device's kept session (signs in with
// "Keep me signed in" or signs out of it) and this tab follows that session.
export function onKeptSessionChange(callback) {
  const listener = (event) => {
    if (event.key === KEY && event.storageArea === localStorage && read(sessionStorage) === null) callback();
  };
  window.addEventListener('storage', listener);
  return () => window.removeEventListener('storage', listener);
}

// All three feature clients share the current tab's login. A late 401 from
// a previous account must never sign out a user who has since signed in.
export async function apiFetch(path, options = {}) {
  const headers = new Headers(options.headers);
  const token = path.startsWith('/api/auth/') ? null : getSession();
  if (token) headers.set('Authorization', 'Bearer ' + token);
  const response = await fetch(apiBase + path, { ...options, headers });
  if (response.status === 401 && token && getSession() === token) {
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
