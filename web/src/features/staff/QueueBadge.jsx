import React, { useEffect, useState } from 'react';
import { getQueueSummary, QUEUE_CHANGED } from './staffApi.js';
import './staff.css';

const POLL_MS = 15000;
// Staff pages each render their own header, so keep the last count between
// pages instead of flashing an empty badge on every navigation.
let lastOpen = null;

// The Queue link in the staff header, with the number of open reports.
export function QueueLink({ current }) {
  const [open, setOpen] = useState(lastOpen);

  useEffect(() => {
    let controller = null;
    function refresh() {
      if (document.visibilityState === 'hidden') return;
      controller?.abort();
      const request = new AbortController();
      controller = request;
      getQueueSummary(request.signal)
        .then((summary) => {
          if (request.signal.aborted) return;
          lastOpen = summary.open;
          setOpen(summary.open);
        })
        // Keep the last known count; the next poll tries again.
        .catch(() => {});
    }
    refresh();
    const timer = setInterval(refresh, POLL_MS);
    window.addEventListener('focus', refresh);
    window.addEventListener(QUEUE_CHANGED, refresh);
    document.addEventListener('visibilitychange', refresh);
    return () => {
      controller?.abort();
      clearInterval(timer);
      window.removeEventListener('focus', refresh);
      window.removeEventListener(QUEUE_CHANGED, refresh);
      document.removeEventListener('visibilitychange', refresh);
    };
  }, []);

  return (
    <a href="#/queue" aria-current={current ? 'page' : undefined}>
      Queue
      {open > 0 && <>
        <span className="nav-badge" aria-hidden="true">{open > 99 ? '99+' : open}</span>
        <span className="visually-hidden">, {open} open {open === 1 ? 'request' : 'requests'}</span>
      </>}
    </a>
  );
}

// Signing out must not show the previous account's count to the next one.
export function forgetQueueCount() {
  lastOpen = null;
}
