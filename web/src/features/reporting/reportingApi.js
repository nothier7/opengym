import demo from './demoData.json';

const apiBase = import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '');
export const usesDemoData = !apiBase;

// Seat 5: call setAuthToken after sign-in so staff requests carry the bearer token.
let authToken = null;
export function setAuthToken(token) {
  authToken = token;
}

async function request(path, signal) {
  const headers = authToken ? { Authorization: `Bearer ${authToken}` } : {};
  const response = await fetch(new URL(path, apiBase), { headers, signal, cache: 'no-store' });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw Object.assign(new Error(body.detail ?? `Request failed (${response.status})`), {
      status: response.status,
    });
  }
  return response;
}

const json = (path, signal) => request(path, signal).then((response) => response.json());

export async function getReport(signal) {
  return usesDemoData ? demo.report : json('/api/staff/reports/maintenance', signal);
}

export async function getRevenue(signal) {
  if (usesDemoData) return demo.revenue;
  return json('/api/staff/revenue', signal).catch((error) => {
    if (error.status === 404) return null;
    throw error;
  });
}

export async function getActiveAds(signal) {
  return usesDemoData ? demo.ads : json('/api/ads/active', signal);
}

// Fetched as a blob because a plain link cannot send the bearer token.
export async function getReportCsv() {
  if (!usesDemoData) return (await request('/api/staff/reports/maintenance.csv')).blob();
  const columns = ['gym_id', 'gym_name', 'status', 'request_count'];
  const quote = (value) => `"${String(value).replaceAll('"', '""')}"`;
  const lines = [columns, ...demo.report.map((row) => columns.map((key) => row[key]))];
  const text = lines.map((line) => line.map(quote).join(',')).join('\r\n');
  return new Blob(['﻿', text], { type: 'text/csv;charset=utf-8' });
}
