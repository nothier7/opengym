import React, { useState } from 'react';
import { getRevenueFile } from './reportingApi.js';

const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const count = (rows, key) => rows.reduce((n, r) =>
  n + (key === 'orders' ? r.orders : Math.round(r.revenue * 100)), 0) / (key === 'orders' ? 1 : 100);
const label = (month) => new Date(month + '-01T12:00:00').toLocaleString('en-US', {
  month: 'short', year: '2-digit',
});

export function RevenueChart({ history }) {
  const [months, setMonths] = useState(12);
  const [metric, setMetric] = useState('revenue');
  const [error, setError] = useState('');
  const [service, setService] = useState('All');
  const start = [...new Set(history.map(r => r.month))].at(-months) ?? history[0]?.month;
  const rows = history.filter(r => r.month >= start && (service === 'All' || r.service === service));
  const groups = [...new Set(rows.map(r => r.month))].map(month => ({
    month, items: rows.filter(r => r.month === month),
  }));
  const peak = Math.max(1, ...groups.map(g => count(g.items, metric)));
  const orders = metric === 'orders';
  const format = value => orders ? value : usd.format(value);
  async function download(ext) {
    setError('');
    try {
      const url = URL.createObjectURL(await getRevenueFile(months, ext, service));
      const link = Object.assign(document.createElement('a'), {
        href: url, download: `opengym-revenue-${service.toLowerCase()}-${months}m.${ext}`,
      });
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    } catch (e) { setError(e.message); }
  }
  return (
    <section className="og-analytics">
      <div className="section-head">
        <h2>Revenue &amp; orders</h2>
        <select aria-label="Service" value={service} onChange={e => setService(e.target.value)}>
          <option value="All">All services</option>
          <option value="Subscription">Subscriptions</option>
          <option value="Advertising">Advertising</option>
        </select>
        <select aria-label="Reporting period" value={months} onChange={e => setMonths(Number(e.target.value))}>
          {[3, 6, 12].map(n => <option key={n} value={n}>Last {n} months</option>)}
        </select>
      </div>
      <div className="og-metrics">
        {service !== 'All' ? <>
          <div><span><i className={service}/>{service} revenue (est.)</span>
            <strong>{usd.format(count(rows, 'revenue'))}</strong></div>
          <div>New orders<strong>{count(rows, 'orders')}</strong></div>
          <div>Monthly average<strong>{usd.format(count(rows, 'revenue') / (groups.length || 1))}</strong></div>
        </> : ['Total', 'Subscription', 'Advertising'].map(name => {
          const subset = rows.filter(r => name === 'Total' || r.service === name);
          const n = count(subset, 'orders');
          return <div key={name}>
            <span><i className={name}/>{name === 'Total' ? 'Est. total revenue' : name}</span>
            <strong>{usd.format(count(subset, 'revenue'))}</strong>
            {n} new order{n === 1 ? '' : 's'}
          </div>;
        })}
      </div>
      <div className="og-toggle">
        {['revenue', 'orders'].map(key => <button type="button" key={key}
          aria-pressed={metric === key} onClick={() => setMetric(key)}>
          {key === 'orders' ? 'Orders' : 'Revenue'} by month
        </button>)}
      </div>
      <div className="og-plot" tabIndex={0} aria-label="Monthly breakdown by service">
        <div className="og-bars" aria-hidden="true">
          {groups.map(({month, items}) => <div key={month}>
            <b>{format(count(items, metric))}</b>
            {items.map(r => <span key={r.service} className={r.service}
              title={r.service + ' · ' + format(r[metric])}
              style={{height: (100 * r[metric] / peak) + '%'}}/>)}
            <small>{label(month)}</small>
          </div>)}
        </div>
      </div>
      <details>
        <summary>Monthly figures by service</summary>
        <div className="og-grid-scroll">
          <table>
            <thead><tr><th>Month</th><th>Service</th><th>Orders</th><th>Est. revenue</th></tr></thead>
            <tbody>{rows.map(r => <tr key={r.month + r.service}>
              <td>{label(r.month)}</td><td>{r.service}</td><td>{r.orders}</td><td>{usd.format(r.revenue)}</td>
            </tr>)}</tbody>
          </table>
        </div>
      </details>
      <p className="note">Each new municipal subscription or platform ad campaign counts once in its start month.
        Estimated revenue adds month-end contract values, using today for the current month and annual prices divided by 12.
        Payments are not tracked.</p>
      <div className="section-head">
        <button type="button" onClick={() => download('csv')}>Revenue CSV</button>
        <button type="button" onClick={() => download('twbx')}>Download Tableau workbook</button>
      </div>
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
