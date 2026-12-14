import React, { useEffect, useState } from "react";
import { getMyMaintenanceRequests, withdrawMaintenanceRequest } from "./api.js";
import { formatDate, useLoad } from "./useLoad.js";
import { isNewlyResolved, markSeen, seenMark } from "./resolvedSeen.js";
import { hideOnError } from "../../photos.jsx";
import "../discovery/discovery.css";
import "./resident.css";

const VIEWS = { all: "All", open: "Open", resolved: "Resolved", withdrawn: "Withdrawn" };
const STATUS_LABELS = { open: "Open", resolved: "Resolved", withdrawn: "Withdrawn" };
const EMPTY_VIEW = {
  all: "You haven't reported any problems yet.",
  open: "Nothing open. Everything you reported has been fixed or withdrawn.",
  resolved: "None of your reports have been resolved yet.",
  withdrawn: "You haven't withdrawn any reports.",
};

// The signed-in resident's maintenance reports and their status.
// Refreshes when the tab regains focus, so a status changed by staff in another
// window shows up without a manual reload.
// Route suggestion: /me/requests  →  <MyRequests />
// With `userId`, reports resolved since the last visit are marked New, and
// opening the page clears the header badge.
export default function MyRequests({ gymHref = (id) => `/gyms/${id}`, userId = null }) {
  const requests = useLoad(getMyMaintenanceRequests, [], true);
  const [view, setView] = useState("all");
  // The seen mark as it was when the page opened: anything resolved after it
  // stays marked New for this visit, even though the page marks it seen.
  const [openedMark, setOpenedMark] = useState(null);

  useEffect(() => {
    if (userId == null || !requests.data) return;
    if (openedMark === null) setOpenedMark(seenMark(userId, requests.data));
    markSeen(userId, requests.data);
  }, [userId, requests.data, openedMark]);

  const rows = requests.data ?? [];
  const counts = { all: rows.length, open: 0, resolved: 0, withdrawn: 0 };
  for (const r of rows) if (r.status in counts) counts[r.status] += 1;
  const visible = view === "all" ? rows : rows.filter((r) => r.status === view);

  return (
    <section className="og-res-panel" aria-labelledby="og-myreq-title">
      <div className="og-res-intro">
        <h1 id="og-myreq-title">My reports</h1>
        <p className="og-res-muted">Problems you've reported and whether the parks department has fixed them.</p>
      </div>

      <div className="og-res-toolbar">
        <div className="og-res-switch" role="group" aria-label="Show reports">
          {Object.entries(VIEWS).map(([key, label]) => (
            <button key={key} type="button" aria-pressed={view === key} onClick={() => setView(key)}>
              {label}
              {requests.data && <span className="og-res-count">{counts[key]}</span>}
            </button>
          ))}
        </div>
        <button type="button" className="og-res-button-secondary" onClick={requests.reload}>
          {requests.loading && requests.data ? "Refreshing…" : "Refresh"}
        </button>
      </div>

      {requests.error && <p className="og-res-message og-res-error" role="alert">{requests.error.message}</p>}
      {requests.loading && !requests.data && <p className="og-res-status" role="status">Loading your reports…</p>}
      {requests.data && !visible.length && (
        <p className="og-res-status" role="status">{EMPTY_VIEW[view]}</p>
      )}

      <ul className="og-res-list">
        {visible.map((r) => (
          <RequestItem
            key={r.request_id}
            request={r}
            fresh={openedMark !== null && isNewlyResolved(r, openedMark)}
            gymHref={gymHref}
            onWithdrawn={(row) => {
              requests.setData((list) => list.map((x) => (x.request_id === row.request_id ? { ...x, ...row } : x)));
              requests.reload(true);
            }}
          />
        ))}
      </ul>
    </section>
  );
}

// One report. An open report can be withdrawn, e.g. if it was sent by mistake
// or the problem went away; the confirmation stays in place, not in a dialog.
function RequestItem({ request: r, fresh, gymHref, onWithdrawn }) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const name = r.equipment_name ?? `Equipment ${r.equipment_type_id}`;

  async function withdraw() {
    setBusy(true);
    setError(null);
    try {
      onWithdrawn(await withdrawMaintenanceRequest(r.request_id));
      setConfirming(false);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const classes = ["og-res-item", fresh && "og-res-item-new", r.status === "withdrawn" && "og-res-item-withdrawn"];
  return (
    <li className={classes.filter(Boolean).join(" ")}>
      <div className="og-res-item-head">
        <div>
          <h3>{name}</h3>
          <p><a href={gymHref(r.gym_id)}>{r.gym_name ?? `Gym ${r.gym_id}`}</a></p>
        </div>
        <span className="og-res-badges">
          {fresh && <span className="og-res-badge new">New</span>}
          <span className={`og-res-badge ${r.status}`}>{STATUS_LABELS[r.status] ?? r.status}</span>
        </span>
      </div>
      <p className="og-res-body">{r.description}</p>
      {r.photo_url && (
        <a className="og-res-photo" data-photo href={r.photo_url} target="_blank" rel="noopener noreferrer">
          <img src={r.photo_url} alt={`Your photo of the ${name.toLowerCase()} (opens in a new tab)`}
            loading="lazy" referrerPolicy="no-referrer" onError={hideOnError} />
        </a>
      )}
      <p className="og-res-meta">
        Report #{r.request_id} · Reported {formatDate(r.created_at)}
        {r.resolved_at && <> · Resolved {formatDate(r.resolved_at)}</>}
        {r.withdrawn_at && <> · Withdrawn {formatDate(r.withdrawn_at)}</>}
      </p>
      {r.status === "open" && r.due_at && (
        <p className="og-res-body og-res-note">
          Repair due <time dateTime={r.due_at}>{formatDate(r.due_at)}</time>
        </p>
      )}
      {r.resolution_note && (
        <p className="og-res-body og-res-note">
          <strong>From the parks department:</strong> {r.resolution_note}
        </p>
      )}
      {r.status === "open" && !confirming && (
        <div className="og-res-own-actions">
          <button type="button" className="og-res-button-secondary" onClick={() => setConfirming(true)}>
            Withdraw report
          </button>
        </div>
      )}
      {r.status === "open" && confirming && (
        <div className="og-res-confirm" role="group" aria-label={`Withdraw report #${r.request_id}`}>
          <p>Withdraw this report? It moves to Withdrawn and staff can no longer resolve it.</p>
          <div className="og-res-own-actions">
            <button type="button" className="og-res-button og-res-danger" disabled={busy} onClick={withdraw} autoFocus>
              {busy ? "Withdrawing…" : "Withdraw report"}
            </button>
            <button type="button" className="og-res-button-secondary" disabled={busy}
              onClick={() => { setConfirming(false); setError(null); }}>Keep it</button>
          </div>
        </div>
      )}
      {error && <p className="og-res-message og-res-error" role="alert">{error}</p>}
    </li>
  );
}
