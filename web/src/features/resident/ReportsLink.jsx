import React, { useEffect, useState } from "react";
import { getMyMaintenanceRequests } from "./api.js";
import { REPORTS_SEEN, countNewlyResolved, seenMark } from "./resolvedSeen.js";

const POLL_MS = 15000;
// The header re-renders on every page; keep the last count per account so the
// badge doesn't flash empty between pages.
const lastCount = new Map();

// The My reports link in the resident header, with the number of reports
// resolved since the resident last opened My reports.
export function ReportsLink({ current, userId }) {
  const [count, setCount] = useState(lastCount.get(userId) ?? 0);

  useEffect(() => {
    let stale = false;
    function refresh() {
      if (document.visibilityState === "hidden") return;
      getMyMaintenanceRequests()
        .then((rows) => {
          if (stale) return;
          const n = countNewlyResolved(rows, seenMark(userId, rows));
          lastCount.set(userId, n);
          setCount(n);
        })
        // Keep the last known count; the next poll tries again.
        .catch(() => {});
    }
    refresh();
    const timer = setInterval(refresh, POLL_MS);
    window.addEventListener("focus", refresh);
    window.addEventListener(REPORTS_SEEN, refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      stale = true;
      clearInterval(timer);
      window.removeEventListener("focus", refresh);
      window.removeEventListener(REPORTS_SEEN, refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [userId]);

  return (
    <a href="#/reports" aria-current={current ? "page" : undefined}>
      My reports
      {count > 0 && <>
        <span className="nav-badge" aria-hidden="true">{count > 99 ? "99+" : count}</span>
        <span className="visually-hidden">, {count} newly resolved</span>
      </>}
    </a>
  );
}
