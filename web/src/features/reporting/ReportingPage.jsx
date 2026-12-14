import { RevenueChart } from './RevenueChart.jsx';
import React, { useCallback, useEffect, useState } from 'react';
import { getHistory, getActiveAds, getReport, getReportCsv, getRevenue, usesDemoData } from './reportingApi.js';
import './reporting.css';

const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });

export function ReportingPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async (signal) => {
    setError('');
    try {
      const [report, revenue, ads, history] = await Promise.all([
        getReport(signal),
        getRevenue(signal),
        getActiveAds(signal),
        usesDemoData ? null : getHistory(signal),
      ]);
      setData({ report, revenue, ads, history });
    } catch (failure) {
      if (failure.name !== 'AbortError') setError(failure.message);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let timer;
    async function refresh() {
      await load(controller.signal);
      if (!controller.signal.aborted) timer = setTimeout(refresh, 3000);
    }
    refresh();
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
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

  const plan = data?.revenue;
  const monthly = plan ? plan.price / (plan.billing_cycle === 'annual' ? 12 : 1) : 0;
  const advertising = data?.ads.reduce((total, ad) => total + Number(ad.monthly_fee), 0);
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
          {data.history && <RevenueChart history={data.history} />}
          <section className="revenue-summary">
            <p className="note"><strong>{money.format(monthly + advertising)} / month</strong> · Active contracts today across all services. Independent of the filters above.</p>
            <div className="og-streams">
              <div>
                <h2>Municipal subscription</h2>
                <strong>{money.format(monthly)}<small> / month</small></strong>
                {plan ? <p>{plan.plan_name} · {money.format(plan.price)} {plan.billing_cycle}</p>
                  : <p>No active subscription.</p>}
              </div>
              <div>
                <h2>Platform advertising</h2>
                <strong>{money.format(advertising)}<small> / month</small></strong>
                {data.ads.length === 0 && <p>No active campaigns.</p>}
                {data.ads.map((ad, index) => (
                  <p key={index}>{ad.partner_name} · {money.format(ad.monthly_fee)} monthly</p>
                ))}
              </div>
            </div>
          </section>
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
                  <tr><th>Gym</th><th>Status</th><th className="request-total">Requests</th></tr>
                </thead>
                <tbody>
                  {data.report.map((row) => (
                    <tr key={`${row.gym_id}-${row.status}`}>
                      <td>{row.gym_name}</td>
                      <td><span className={'status-badge status-' + row.status}>{row.status}</span></td>
                      <td className="request-total">{row.request_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        </>
      )}
    </main>
  );
}
