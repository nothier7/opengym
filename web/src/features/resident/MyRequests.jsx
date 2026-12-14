import React, { useEffect, useState } from "react";
import { getMyMaintenanceRequests } from "./api.js";
import { formatDate, useLoad } from "./useLoad.js";
import { isNewlyResolved, markSeen, seenMark } from "./resolvedSeen.js";
import "../discovery/discovery.css";
import "./resident.css";

const VIEWS = { all: "All", open: "Open", resolved: "Resolved" };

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
  const counts = { all: rows.length, open: 0, resolved: 0 };
  for (const r of rows) counts[r.status] += 1;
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
        <p className="og-res-status" role="status">
          {view === "all" ? "You haven't reported any problems yet." :
            view === "open" ? "Nothing open. Everything you reported has been fixed." :
              "None of your reports have been resolved yet."}
        </p>
      )}

      <ul className="og-res-list">
        {visible.map((r) => {
          const fresh = openedMark !== null && isNewlyResolved(r, openedMark);
          return (
          <li key={r.request_id} className={fresh ? "og-res-item og-res-item-new" : "og-res-item"}>
            <div className="og-res-item-head">
              <div>
                <h3>{r.equipment_name ?? `Equipment ${r.equipment_type_id}`}</h3>
                <p><a href={gymHref(r.gym_id)}>{r.gym_name ?? `Gym ${r.gym_id}`}</a></p>
              </div>
              <span className="og-res-badges">
                {fresh && <span className="og-res-badge new">New</span>}
                <span className={`og-res-badge ${r.status}`}>
                  {r.status === "resolved" ? "Resolved" : "Open"}
                </span>
              </span>
            </div>
            <p className="og-res-body">{r.description}</p>
            <p className="og-res-meta">
              Report #{r.request_id} · Reported {formatDate(r.created_at)}
              {r.resolved_at && <> · Resolved {formatDate(r.resolved_at)}</>}
            </p>
            {r.resolution_note && (
              <p className="og-res-body og-res-note">
                <strong>From the parks department:</strong> {r.resolution_note}
              </p>
            )}
          </li>
          );
        })}
      </ul>
    </section>
  );
}
