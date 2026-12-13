import { apiFetch } from '../../auth/session.js';
import { apiBase } from '../../apiBase.js';
import demo from '../reporting/demoData.json';

export async function listSponsoredAds(signal) {
  if (!apiBase) {
    return demo.ads.map(({ partner_name, image_url }) => ({ partner_name, image_url }));
  }

  const response = await apiFetch('/api/ads/active', { signal, cache: 'no-store' });
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.json();
}
