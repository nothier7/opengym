import fixtures from './requests.json';

const apiBase = import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '');
export const usesDemoData = !apiBase;

// Seat 5: call setAuthToken after sign-in so staff requests carry the bearer token.
let authToken = null;
export function setAuthToken(token) {
  authToken = token;
}

export class StaffApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function request(path, { method = 'GET', signal } = {}) {
  const headers = authToken ? { Authorization: `Bearer ${authToken}` } : {};
  const response = await fetch(new URL(path, apiBase), { method, headers, signal });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new StaffApiError(response.status, body.detail ?? `Request failed (${response.status})`);
  }
  return response.json();
}

// Demo mode keeps changes in memory so resolving works without a backend.
let demoRows = fixtures.map((row) => ({ ...row }));

export async function listStaffRequests(signal) {
  if (!usesDemoData) return request('/api/staff/maintenance-requests', { signal });
  return demoRows.map((row) => ({ ...row }));
}

export async function resolveStaffRequest(requestId) {
  if (!usesDemoData) {
    return request(`/api/staff/maintenance-requests/${requestId}/resolve`, { method: 'POST' });
  }
  const row = demoRows.find((item) => item.request_id === requestId);
  if (!row) throw new StaffApiError(404, 'Maintenance request not found.');
  if (row.status !== 'open') throw new StaffApiError(409, 'Request is already resolved.');
  row.status = 'resolved';
  row.resolved_at = new Date().toISOString();
  return { ...row };
}
