import { apiFetch } from '../../auth/session.js';
import fixtures from './requests.json';

import { apiBase } from '../../apiBase.js';
export const usesDemoData = !apiBase;

export class StaffApiError extends Error {
  constructor(status, message, detail) {
    super(typeof message === 'string' ? message : `Request failed (${status})`);
    this.status = status;
    this.detail = detail;
  }
}

async function request(path, { method = 'GET', signal, body } = {}) {
  const headers = body ? { 'Content-Type': 'application/json' } : undefined;
  const response = await apiFetch(path, {
    method, signal, headers, body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new StaffApiError(response.status, body.detail ?? `Request failed (${response.status})`, body.detail);
  }
  return response.status === 204 ? null : response.json();
}

// Demo mode keeps changes in memory so resolving works without a backend.
let demoRows = fixtures.map((row) => ({ ...row }));

export async function listStaffRequests(signal) {
  if (!usesDemoData) return request('/api/staff/maintenance-requests', { signal });
  return demoRows.map((row) => ({ ...row }));
}

const demoStaff = [{ user_id: 3, name: 'Sam Patel' }];

export async function listAssignees(signal) {
  return usesDemoData ? demoStaff : request('/api/staff/assignees', { signal });
}

export async function scheduleRepair(id, changes) {
  if (!usesDemoData) {
    return request(`/api/staff/maintenance-requests/${id}/schedule`, { method: 'PATCH', body: changes });
  }
  const row = demoRows.find((item) => item.request_id === id);
  if (!row || row.status !== 'open') throw new StaffApiError(409, 'Only open requests can be scheduled.');
  Object.assign(row, changes);
  row.assignee_name = demoStaff.find((s) => s.user_id === row.assigned_to_user_id)?.name ?? null;
  return { ...row };
}

export async function resolveStaffRequest(requestId, conditionStatus, resolutionNote) {
  const note = resolutionNote?.trim() || null;
  if (!usesDemoData) {
    const body = {};
    if (conditionStatus) body.condition_status = conditionStatus;
    if (note) body.resolution_note = note;
    return request(`/api/staff/maintenance-requests/${requestId}/resolve`, {
      method: 'POST',
      body: Object.keys(body).length ? body : undefined,
    });
  }
  const row = demoRows.find((item) => item.request_id === requestId);
  if (!row) throw new StaffApiError(404, 'Maintenance request not found.');
  if (row.status !== 'open') throw new StaffApiError(409, 'Request is already resolved.');
  row.status = 'resolved';
  row.resolved_at = new Date().toISOString();
  row.resolution_note = note;
  if (conditionStatus) row.condition_status = conditionStatus;
  return { ...row };
}

// Equipment inventory. These need the API: the equipment page only exists in
// the full app (main.jsx), which always has an API base.
export function listStaffGyms(signal) {
  return request('/api/staff/gyms', { signal });
}

export function listEquipmentTypes(signal) {
  return request('/api/staff/equipment-types', { signal });
}

export function addGymEquipment(gymId, item) {
  return request(`/api/staff/gyms/${gymId}/equipment`, { method: 'POST', body: item });
}

// Types are shared by every municipality. A name already in use (ignoring
// case) is a 409 whose detail names the existing type.
export function createEquipmentType(type) {
  return request('/api/staff/equipment-types', { method: 'POST', body: type });
}

// Only equipment no report refers to can be removed (409 otherwise).
export function removeGymEquipment(gymId, equipmentTypeId) {
  return request(`/api/staff/gyms/${gymId}/equipment/${equipmentTypeId}`, { method: 'DELETE' });
}

export function updateGymEquipment(gymId, equipmentTypeId, changes) {
  return request(`/api/staff/gyms/${gymId}/equipment/${equipmentTypeId}`, {
    method: 'PATCH', body: changes,
  });
}

// Gym listings: register a gym in your municipality, or edit one you manage.
// GET /api/staff/gyms (listStaffGyms) returns the listing fields too.
export function registerGym(listing) {
  return request('/api/staff/gyms', { method: 'POST', body: listing });
}

export function updateGym(gymId, changes) {
  return request(`/api/staff/gyms/${gymId}`, { method: 'PATCH', body: changes });
}

// Open and resolved counts for the signed-in staff member's municipality.
export function getQueueSummary(signal) {
  return request('/api/staff/maintenance-requests/summary', { signal });
}

// The queue page announces its own changes so the header badge updates at once.
export const QUEUE_CHANGED = 'opengym:queue-changed';
export function announceQueueChange() {
  window.dispatchEvent(new Event(QUEUE_CHANGED));
}

// Review moderation at the staff member's gyms (needs the API).
export function listStaffReviews(signal) {
  return request('/api/staff/reviews', { signal });
}

export function setReviewHidden(reviewId, hidden) {
  return request(`/api/staff/reviews/${reviewId}/${hidden ? 'hide' : 'unhide'}`, { method: 'POST' });
}
