import React, { useCallback, useEffect, useState } from 'react';
import { getActiveAds, getReport, getReportCsv, getRevenue, usesDemoData } from './reportingApi.js';
import './reporting.css';

const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });

export function ReportingPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async (signal) => {
    setError('');
    try {
      const [report, revenue, ads] = await Promise.all([
        getReport(signal),
        getRevenue(signal),
        getActiveAds(signal),
      ]);
      setData({ report, revenue, ads });
    } catch (failure) {
      if (failure.name !== 'AbortError') setError(failure.message);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal);
    return () => controller.abort();
  }, [load]);

  async function exportCsv() {
    setError('');
    try {
      const url = URL.createObjectURL(await getReportCsv());
      const link = Object.assign(document.createElement('a'), {
        href: url,
        download: 'maintenance-report.csv',
      });
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (failure) {
      setError(failure.message);
    }
  }

  return (
    <main className="reporting">
      <header>
        <h1>Reports and revenue</h1>
        {usesDemoData && <span className="note">Sample data</span>}
      </header>
      {error && <p role="alert" className="error">{error}</p>}
      {!data && !error && <p>Loading…</p>}
      {data && (
        <>
          <section>
            <div className="section-head">
              <h2>Maintenance requests by gym</h2>
              <button type="button" onClick={() => load()}>Refresh</button>
              <button type="button" onClick={exportCsv}>Export for Excel</button>
            </div>
            {data.report.length === 0 ? (
              <p>No maintenance requests yet.</p>
            ) : (
              <table>
                <thead>
                  <tr><th>Gym</th><th>Status</th><th className="count">Requests</th></tr>
                </thead>
                <tbody>
                  {data.report.map((row) => (
                    <tr key={`${row.gym_id}-${row.status}`}>
                      <td>{row.gym_name}</td>
                      <td>{row.status}</td>
                      <td className="count">{row.request_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
          <section>
            <h2>Municipal subscription</h2>
            {data.revenue ? (
              <p>
                <strong>{data.revenue.plan_name}</strong> plan, {money.format(data.revenue.price)}{' '}
                billed {data.revenue.billing_cycle === 'annual' ? 'annually' : 'monthly'}
              </p>
            ) : (
              <p>No active subscription.</p>
            )}
          </section>
          <section>
            <h2>Sponsored</h2>
            {data.ads.length === 0 && <p>No active ads.</p>}
            {data.ads.map((ad) => (
              <figure key={ad.image_url}>
                <img src={ad.image_url} alt={`Ad for ${ad.partner_name}`} />
                <figcaption>Sponsored by {ad.partner_name}</figcaption>
              </figure>
            ))}
          </section>
        </>
      )}
    </main>
  );
}
