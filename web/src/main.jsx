import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { apiBase } from './apiBase.js';
import { DiscoveryPage } from './features/discovery/DiscoveryPage.jsx';
import { GymReviews, MyRequests, ReportProblemForm } from './features/resident/index.js';
import { StaffQueuePage } from './features/staff/StaffQueuePage.jsx';
import { ReportingPage } from './features/reporting/ReportingPage.jsx';
import { Login } from './auth/Login.jsx';
import { request, setSession } from './auth/session.js';
import './shell.css';

function App() {
  const [route, setRoute] = useState(location.hash.slice(1) || '/');
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(sessionStorage.getItem('og.session')));
  const [returnTo, setReturnTo] = useState('/');
  useEffect(() => {
    function change() {
      setRoute(location.hash.slice(1) || '/');
      window.scrollTo(0, 0);
    }
    window.addEventListener('hashchange', change);
    const token = sessionStorage.getItem('og.session');
    if (token) {
      setSession(token);
      request('/me').then(setUser).catch(() => setSession(null)).finally(() => setLoading(false));
    }
    return () => window.removeEventListener('hashchange', change);
  }, []);
  if (loading) return <p role="status">Opening OpenGym…</p>;

  const staff = user?.role === 'staff';
  const resident = user?.role === 'resident';
  const [, page, id, action] = route.split('/');
  const gymId = Number(id);
  const gymHref = (gym) => '#/gyms/' + gym;
  const header = <header className="site-header">
    <a href="#/" className="wordmark" translate="no">Open<span>Gym</span></a>
    <nav aria-label="Main">
      <a href="#/" aria-current={page === '' ? 'page' : undefined}>Explore</a>
      {resident && <a href="#/reports" aria-current={page === 'reports' ? 'page' : undefined}>My reports</a>}
      {staff && <>
        <a href="#/queue" aria-current={page === 'queue' ? 'page' : undefined}>Queue</a>
        <a href="#/revenue" aria-current={page === 'revenue' ? 'page' : undefined}>Reports &amp; revenue</a>
      </>}
      {user ? <button onClick={() => { setSession(null); setUser(null); setReturnTo('/'); location.hash = '/'; }}>
        {user.first_name} · Sign out
      </button> : <a href="#/login" onClick={() => setReturnTo(page === 'login' ? '/' : route)}>Sign in</a>}
    </nav>
  </header>;

  if (page === 'queue' && staff) return <StaffQueuePage header={header} />;
  let content;
  if (page === 'login' || (!user && (page === 'reports' || action === 'report'))) {
    content = <Login onLogin={(account) => {
      setUser(account);
      location.hash = account.role === 'staff' ? '/queue' : (page === 'login' ? returnTo : route);
    }} />;
  } else if (page === 'revenue' && staff) content = <ReportingPage />;
  else if (page === 'reports' && resident) {
    content = <main className="og-res-page"><MyRequests gymHref={gymHref} /></main>;
  } else if (page === 'gyms' && gymId && (action === 'reviews' || (resident && action === 'report'))) {
    content = <main className="og-res-page" key={route}>
      <div className="og-actions">
        <a href={gymHref(gymId)}>← Gym details</a>
        {action === 'report' ? <a href={gymHref(gymId) + '/reviews'}>Reviews</a> :
          !staff && <a href={gymHref(gymId) + '/report'}>Report a problem</a>}
      </div>
      {action === 'reviews' ? <GymReviews gymId={gymId} canPost={resident} /> :
        <ReportProblemForm gymId={gymId} myRequestsHref="#/reports" />}
    </main>;
  } else {
    return <DiscoveryPage key={route} header={header} initialId={gymId || null} canReport={!staff} />;
  }
  return <>{header}{content}</>;
}

createRoot(document.getElementById('root')).render(apiBase ? <App /> : <DiscoveryPage />);
