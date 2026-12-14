import React, { useEffect, useState } from 'react';
import { isPhotoLink } from '../../photos.jsx';
import {
  announceQueueChange, listStaffRequests, resolveStaffRequest, usesDemoData,
} from './staffApi.js';
import '../discovery/discovery.css';
import './staff.css';

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' });
const formatDate = (value) => dateFormat.format(new Date(value));
const CONDITIONS = ['good', 'fair', 'poor'];
const MAX_NOTE = 1000;
const VIEWS = { open: 'Open', resolved: 'Resolved', withdrawn: 'Withdrawn' };
const EMPTY = {
  open: 'No open requests. Everything’s been handled.',
  resolved: 'No resolved requests yet.',
  withdrawn: 'No requests have been withdrawn.',
};

function errorMessage(error) {
  if (error.status === 403) return 'Only municipal staff can resolve requests.';
  if (error.status === 404) return 'This request is no longer in your queue.';
  if (error.status === 409) {
    return /withdrew/i.test(error.message) ? 'The resident withdrew this request.' : 'This request was already resolved.';
  }
  if (error.status === 422) return 'Check the resolution note: up to 1,000 characters.';
  return 'The request couldn’t be resolved. Try again.';
}

function RequestCard({ request, onResolved, onStale }) {
  const [confirming, setConfirming] = useState(false);
  const [condition, setCondition] = useState(
    CONDITIONS.includes(request.condition_status) ? request.condition_status : 'fair',
  );
  const [note, setNote] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(null);
  const isOpen = request.status === 'open';
  const noteId = `resolution-note-${request.request_id}`;

  async function resolve() {
    setPending(true);
    setError(null);
    try {
      onResolved(await resolveStaffRequest(request.request_id, condition, note));
    } catch (failure) {
      setConfirming(false);
      // 404/409 mean the server's view changed: reload so the queue matches it,
      // and report it at the page level because this card may move or disappear.
      if (failure.status === 404 || failure.status === 409) onStale(errorMessage(failure));
      else setError(errorMessage(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <li className="request-card">
      <div className="request-heading">
        <div>
          <h3>{request.equipment_name}</h3>
          <p className="muted">{request.gym_name}</p>
        </div>
        <span className={`status-badge status-${request.status}`}>
          {VIEWS[request.status] ?? request.status}
        </span>
      </div>
      <p className="request-description">{request.description}</p>
      {request.photo_url && isPhotoLink(request.photo_url) && (
        <a href={request.photo_url} target="_blank" rel="noopener noreferrer">
          View report photo ↗
        </a>
      )}
      <p className="request-meta">
        Request #{request.request_id} · Reported {formatDate(request.created_at)}
        {request.resolved_at && <> · Resolved {formatDate(request.resolved_at)}</>}
        {request.withdrawn_at && <> · Withdrawn by the resident {formatDate(request.withdrawn_at)}</>}
      </p>
      {request.resolution_note && (
        <p className="resolution-note"><strong>Resolution note:</strong> {request.resolution_note}</p>
      )}
      {error && <p className="request-error" role="alert">{error}</p>}
      {isOpen && (
        <div className="request-actions">
          {confirming ? (
            <>
              <label className="resolution-condition">
                Equipment condition after repair
                <select value={condition} onChange={(event) => setCondition(event.target.value)}>
                  {CONDITIONS.map((value) => (
                    <option key={value} value={value}>{value[0].toUpperCase() + value.slice(1)}</option>
                  ))}
                </select>
              </label>
              <label className="resolution-note-field" htmlFor={noteId}>
                Resolution note <span className="muted">(optional, the resident sees it)</span>
                <textarea id={noteId} value={note} maxLength={MAX_NOTE} rows={2}
                  placeholder="For example: tightened both bolts on the left bar."
                  onChange={(event) => setNote(event.target.value)} />
              </label>
              <span>Resolve the request and save this equipment condition.</span>
              <button type="button" className="button-primary" onClick={resolve} disabled={pending}>
                {pending ? 'Resolving…' : 'Confirm'}
              </button>
              <button type="button" className="button-secondary"
                onClick={() => setConfirming(false)} disabled={pending}>
                Cancel
              </button>
            </>
          ) : (
            <button type="button" className="button-primary" onClick={() => setConfirming(true)}>
              Mark resolved
            </button>
          )}
        </div>
      )}
    </li>
  );
}

export function StaffQueuePage({ header }) {
  const [requests, setRequests] = useState(null);
  const [loadError, setLoadError] = useState(false);
  const [view, setView] = useState('open');
  const [notice, setNotice] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(false);
    listStaffRequests(controller.signal).then((rows) => {
      if (!controller.signal.aborted) setRequests(rows);
    }).catch(() => {
      if (!controller.signal.aborted) setLoadError(true);
    });
    return () => controller.abort();
  }, [reloadKey]);

  useEffect(() => {
    const refresh = () => setReloadKey((key) => key + 1);
    const timer = setInterval(refresh, 3000);
    window.addEventListener('focus', refresh);
    return () => {
      clearInterval(timer);
      window.removeEventListener('focus', refresh);
    };
  }, []);

  function handleResolved(updated) {
    setReloadKey((key) => key + 1);
    setRequests((rows) => rows.map((row) => (row.request_id === updated.request_id ? updated : row)));
    setNotice(
      `Request #${updated.request_id} resolved. Equipment condition: ${updated.condition_status}.`
      + (updated.resolution_note ? ' Note saved for the resident.' : ''),
    );
  }

  function handleStale(message) {
    setNotice(message);
    setReloadKey((key) => key + 1);
  }

  const counts = { open: 0, resolved: 0, withdrawn: 0 };
  for (const row of requests ?? []) if (row.status in counts) counts[row.status] += 1;
  const visible = (requests ?? []).filter((row) => row.status === view);

  // Keep the header badge in step with this page, which refreshes more often:
  // after a resolve, a stale 404/409 reload, or a new resident report.
  const openCount = requests ? counts.open : null;
  useEffect(() => {
    if (openCount !== null) announceQueueChange();
  }, [openCount]);

  return (
    <>
      <a className="skip-link" href="#staff-queue">Skip to maintenance queue</a>
      {header ?? <header className="site-header">
        <span className="wordmark" translate="no">Open<span>Gym</span> <small>Staff</small></span>
        {usesDemoData && <span className="demo-label">Demo requests</span>}
      </header>}
      <main className="staff" id="staff-queue" tabIndex={-1}>
        <section className="staff-panel" aria-labelledby="staff-title">
          <div className="staff-intro">
            <h1 id="staff-title">Maintenance queue</h1>
            <p className="muted">Reports from residents about equipment at your municipality’s gyms.</p>
          </div>
          <div className="staff-toolbar">
            <div className="view-switch" role="group" aria-label="Show requests">
              {Object.keys(VIEWS).map((name) => (
                <button key={name} type="button" aria-pressed={view === name}
                  onClick={() => setView(name)}>
                  {VIEWS[name]}
                  {requests && <span className="count">{counts[name]}</span>}
                </button>
              ))}
            </div>
            <button type="button" className="button-secondary"
              onClick={() => setReloadKey((key) => key + 1)}>
              Refresh
            </button>
          </div>
          <p className={notice ? 'notice' : 'visually-hidden'} role="status">{notice}</p>
          {loadError && <p role="alert">The queue couldn’t load. Select Refresh to try again.</p>}
          {!requests && !loadError && <p role="status">Loading requests…</p>}
          {requests && !visible.length && (
            <p className="empty" role="status">
              {EMPTY[view]}
            </p>
          )}
          <ul className="request-list">
            {visible.map((row) => (
              <RequestCard key={row.request_id} request={row}
                onResolved={handleResolved} onStale={handleStale} />
            ))}
          </ul>
        </section>
      </main>
    </>
  );
}
