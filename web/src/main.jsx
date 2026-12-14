import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { apiBase } from './apiBase.js';
import { DiscoveryPage } from './features/discovery/DiscoveryPage.jsx';
import { GymReviews, MyRequests, ReportProblemForm, ReportsLink } from './features/resident/index.js';
import { StaffQueuePage } from './features/staff/StaffQueuePage.jsx';
import { StaffEquipmentPage } from './features/staff/StaffEquipmentPage.jsx';
import { StaffListingsPage } from './features/staff/StaffListingsPage.jsx';
import { StaffReviewsPage } from './features/staff/StaffReviewsPage.jsx';
import { QueueLink, forgetQueueCount } from './features/staff/QueueBadge.jsx';
import { ReportingPage } from './features/reporting/ReportingPage.jsx';
import { Login } from './auth/Login.jsx';
import { Signup } from './auth/Signup.jsx';
import { Account } from './auth/Account.jsx';
import { getSession, onKeptSessionChange, request, setSession } from './auth/session.js';
import './shell.css';

const readOnly = import.meta.env.VITE_PREVIEW === '1';
const STAFF_PAGES = ['/queue', '/equipment', '/listings', '/reviews', '/revenue'];
const AUTH_PAGES = ['/login', '/signup'];

function App() {
  const [route, setRoute] = useState(location.hash.slice(1) || '/');
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(!readOnly && Boolean(getSession()));
  const [returnTo, setReturnTo] = useState('/');
  useEffect(() => {
    function change() {
      setRoute(location.hash.slice(1) || '/');
      window.scrollTo(0, 0);
    }
    function expired() {
      forgetQueueCount();
      setUser(null);
      setReturnTo(location.hash.slice(1) || '/');
      location.hash = '/login';
    }
    window.addEventListener('hashchange', change);
    window.addEventListener('opengym:expired', expired);
    if (readOnly) setSession(null);
    else if (getSession()) {
      request('/me').then(setUser).catch(() => setSession(null)).finally(() => setLoading(false));
    }
    // Another tab signed in or out of the session kept for this device.
    const stopFollowing = onKeptSessionChange(() => location.reload());
    return () => {
      window.removeEventListener('hashchange', change);
      window.removeEventListener('opengym:expired', expired);
      stopFollowing();
    };
  }, []);
  if (loading) return <p role="status">Opening OpenGym…</p>;

  const staff = user?.role === 'staff';
  const resident = user?.role === 'resident';
  const [, page, id, action] = route.split('/');
  const gymId = Number(id);
  const gymHref = (gym) => '#/gyms/' + gym;
  const authPage = AUTH_PAGES.includes('/' + page);
  const header = <header className="site-header">
    <a href="#/" className="wordmark" translate="no">Open<span>Gym</span></a>
    <nav aria-label="Main">
      <a href="#/" aria-current={page === '' ? 'page' : undefined}>Explore</a>
      {resident && <ReportsLink current={page === 'reports'} userId={user.user_id} />}
      {staff && <>
        <QueueLink current={page === 'queue'} />
        <a href="#/equipment" aria-current={page === 'equipment' ? 'page' : undefined}>Equipment</a>
        <a href="#/listings" aria-current={page === 'listings' ? 'page' : undefined}>Listings</a>
        <a href="#/reviews" aria-current={page === 'reviews' ? 'page' : undefined}>Reviews</a>
        <a href="#/revenue" aria-current={page === 'revenue' ? 'page' : undefined}>Reports &amp; revenue</a>
      </>}
      {user && <a href="#/account" aria-current={page === 'account' ? 'page' : undefined}>
        {user.first_name}<span className="visually-hidden"> · Account</span>
      </a>}
      {readOnly ? <span>Read-only preview</span> : user ? <button onClick={() => { setSession(null); forgetQueueCount(); setUser(null); setReturnTo('/'); location.hash = '/'; }}>
        Sign out
      </button> : <a href="#/login" onClick={() => { if (!authPage) setReturnTo(route); }}>Sign in</a>}
    </nav>
  </header>;

  if (page === 'queue' && staff) return <StaffQueuePage header={header} />;
  if (page === 'equipment' && staff) return <StaffEquipmentPage header={header} />;
  if (page === 'listings' && staff) return <StaffListingsPage header={header} />;
  if (page === 'reviews' && staff) return <StaffReviewsPage header={header} />;
  let content;
  const staffOnly = STAFF_PAGES.includes('/' + page);
  const residentOnly = page === 'reports' || action === 'report';
  const accountPage = page === 'account';
  if (!readOnly && !user && (authPage || residentOnly || staffOnly || accountPage)) {
    const signedIn = (account) => {
      setUser(account);
      const target = authPage ? returnTo : route;
      const staffPage = STAFF_PAGES.includes(target);
      if (account.role === 'staff') location.hash = staffPage || target === '/account' ? target : '/queue';
      else location.hash = staffPage || AUTH_PAGES.includes(target) ? '/' : target;
      setReturnTo('/');
    };
    // A new account is always a resident, so it returns to where the visitor was.
    content = page === 'signup' ? <Signup onLogin={signedIn} /> :
      <Login onLogin={signedIn} onCreateAccount={() => { if (!authPage) setReturnTo(route); }} />;
  } else if ((staffOnly && !staff) || (residentOnly && !resident)) {
    content = <main className="og-login og-res-panel">
      <h1>{readOnly ? 'Read-only preview' : staffOnly ? 'Staff access only' : 'Resident access only'}</h1>
      <p>{readOnly ? 'You can browse equipment and reviews in this preview.' : 'Sign out to switch accounts.'}</p>
      <a href="#/">Explore gyms</a>
    </main>;
  } else if (accountPage && user) {
    content = <Account user={user} onUserChange={setUser} />;
  } else if (page === 'revenue' && staff) content = <ReportingPage />;
  else if (page === 'reports' && resident) {
    content = <main className="og-res-page"><MyRequests gymHref={gymHref} userId={user.user_id} /></main>;
  } else if (page === 'gyms' && gymId && (action === 'reviews' || (resident && action === 'report'))) {
    content = <main className="og-res-page" key={route}>
      <div className="og-actions">
        <a href={gymHref(gymId)}>← Gym details</a>
        {action === 'report' ? <a href={gymHref(gymId) + '/reviews'}>Reviews</a> :
          !staff && !readOnly && <a href={gymHref(gymId) + '/report'}>Report a problem</a>}
      </div>
      {action === 'reviews' ? <GymReviews key={user?.user_id} gymId={gymId} canPost={resident} userId={resident ? user.user_id : null} /> :
        <ReportProblemForm gymId={gymId} myRequestsHref="#/reports" />}
    </main>;
  } else {
    return <DiscoveryPage key={route} header={header} initialId={gymId || null} canReport={!staff && !readOnly} />;
  }
  return <>{header}{content}</>;
}

createRoot(document.getElementById('root')).render(apiBase ? <App /> : <DiscoveryPage />);
