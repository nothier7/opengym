import React, { useEffect, useState } from 'react';
import { request } from '../../auth/session.js';

const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const maintenance = '/staff/reports/maintenance';

export function Reports() {
  const [report, setReport] = useState(null);
  const [error, setError] = useState('');
  const [downloadError, setDownloadError] = useState('');
  useEffect(() => {
    let active = true;
    let next;
    async function refresh() {
      try {
        const [plan, ads, rows] = await Promise.all([
          request('/staff/revenue'), request('/staff/advertising'), request(maintenance),
        ]);
        if (active) {
          setReport({ plan, ads, rows });
          setError('');
        }
      } catch (err) {
        if (active) setError(err.message);
      }
      if (active) next = setTimeout(refresh, 3000);
    }
    refresh();
    return () => { active = false; clearTimeout(next); };
  }, []);
  async function download() {
    try {
      setDownloadError('');
      const link = document.createElement('a');
      link.href = URL.createObjectURL(await request(maintenance + '.csv'));
      link.download = 'maintenance.csv';
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 5000);
    } catch (err) { setDownloadError(err.message); }
  }
  if (!report) return <main className="staff"><p role="status">{error || 'Loading reports…'}</p></main>;
  const { plan, ads, rows } = report;
  const recurring = plan ? plan.price / (plan.billing_cycle === 'annual' ? 12 : 1) : 0;
  const sponsorship = ads.reduce((sum, a) => sum + Number(a.monthly_fee), 0);
  return <main className="staff og-report">
    {error && <p role="alert">Showing the last available data. {error}</p>}
    <section className="staff-panel">
      <div className="staff-intro">
        <h1>Revenue</h1>
        <p className="muted">Monthly value of active contracts. OpenGym does not track payments.</p>
      </div>
      <div className="og-streams">
        <div>
          <h2>Municipal subscription</h2>
          <strong>{money.format(recurring)}<small> / month</small></strong>
          {plan ? <p>{plan.plan_name} · {money.format(plan.price)} {plan.billing_cycle}</p>
            : <p>No active plan for your municipality.</p>}
        </div>
        <div>
          <h2>Platform advertising</h2>
          <strong>{money.format(sponsorship)}<small> / month</small></strong>
          {ads.map((a, i) => <p key={i}>{a.partner_name} · {money.format(a.monthly_fee)} monthly</p>)}
          {!ads.length && <p>No active campaigns.</p>}
        </div>
      </div>
    </section>
    <section className="staff-panel">
      <div className="staff-toolbar">
        <h2>Maintenance by gym</h2>
        <button type="button" className="button-secondary" onClick={download}>Download CSV</button>
      </div>
      {downloadError && <p role="alert">{downloadError}</p>}
      <table>
        <thead><tr><th>Gym</th><th>Status</th><th>Requests</th></tr></thead>
        <tbody>{rows.map(row => <tr key={row.gym_id + row.status}>
          <td>{row.gym_name}</td>
          <td><span className={'status-badge status-' + row.status}>{row.status}</span></td>
          <td>{row.request_count}</td>
        </tr>)}</tbody>
      </table>
    </section>
  </main>;
}
