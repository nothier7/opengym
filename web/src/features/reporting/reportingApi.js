import { apiFetch } from '../../auth/session.js';
import demo from './demoData.json';

import { apiBase } from '../../apiBase.js';
export const usesDemoData = !apiBase;

async function request(path, signal) {
  const response = await apiFetch(path, { signal, cache: 'no-store' });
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
  return usesDemoData ? demo.ads : json('/api/staff/advertising', signal);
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

export const getHistory = signal => json('/api/staff/reports/revenue', signal);
export const getRevenueFile = async (months, ext, service) =>
  (await request(`/api/staff/reports/revenue?months=${months}&export=${ext}&service=${service}`)).blob();
