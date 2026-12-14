// TEMPORARY: mounts the resident screens at /resident.html until Seat 5 adds
// routing and sign-in. Seat 5: register the three screens, then delete this
// file and web/resident.html.
import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import { usesDemoData } from "./api.js";
import { GymReviews, MyRequests, ReportProblemForm } from "./index.js";
import "../discovery/discovery.css";
import "./resident.css";

const USERS = { 1: "Maya (resident)", 2: "Evan (resident)", 3: "Sam (staff)" };
const VIEWS = { reviews: "Reviews", report: "Report a problem", mine: "My reports" };

// Read the stored test user, saving the default so the first request sends it.
function readDevUser() {
  try {
    const id = localStorage.getItem("opengym_dev_user_id") ?? "1";
    localStorage.setItem("opengym_dev_user_id", id);
    return id;
  } catch {
    return "1";
  }
}

// Slim testing strip: switches gym and test user until real sign-in exists.
const testBar = {
  display: "flex", flexWrap: "wrap", alignItems: "center", gap: "4px 14px",
  padding: "3px clamp(16px, 3vw, 40px)", background: "#e8edf0",
  borderBottom: "1px solid var(--line)", color: "var(--muted)", fontSize: "0.75rem",
};
const testSelect = { font: "inherit", padding: "0 2px" };

function DevResidentShell() {
  const [user, setUser] = useState(readDevUser);
  const [view, setView] = useState("reviews");
  const [gymId, setGymId] = useState(1);

  function pickUser(id) {
    try {
      localStorage.setItem("opengym_dev_user_id", id);
    } catch {
      /* private mode */
    }
    setUser(id);
  }

  return (
    <>
      <a className="skip-link" href="#resident-main">Skip to content</a>
      <header className="site-header">
        <span className="wordmark" translate="no">
          Open<span>Gym</span>{" "}
          <small style={{ marginLeft: 6, color: "#d4dce0", fontSize: "0.8rem", fontWeight: 600, letterSpacing: 0 }}>
            Resident
          </small>
        </span>
        {usesDemoData && <span className="demo-label">Demo data</span>}
      </header>
      <div style={testBar}>
        <span>Testing</span>
        {!usesDemoData && (
          <label>
            Signed in as{" "}
            <select style={testSelect} value={user} onChange={(e) => pickUser(e.target.value)}>
              {Object.entries(USERS).map(([id, name]) => (
                <option key={id} value={id}>{name}</option>
              ))}
            </select>
          </label>
        )}
        <label>
          Gym{" "}
          <select style={testSelect} value={gymId} onChange={(e) => setGymId(Number(e.target.value))}>
            <option value={1}>Gym 1</option>
            <option value={2}>Gym 2</option>
          </select>
        </label>
      </div>
      <main className="og-res-page" id="resident-main" tabIndex={-1}>
        <nav className="og-res-switch" aria-label="Resident screens" style={{ marginBottom: 16 }}>
          {Object.entries(VIEWS).map(([key, label]) => (
            <button key={key} type="button" aria-pressed={view === key} onClick={() => setView(key)}>
              {label}
            </button>
          ))}
        </nav>
        <div key={`${user}-${view}-${gymId}`}>
          {view === "reviews" && <GymReviews gymId={gymId} userId={usesDemoData ? 1 : Number(user)} />}
          {view === "report" && <ReportProblemForm gymId={gymId} myRequestsHref="#" />}
          {view === "mine" && <MyRequests gymHref={() => "#"} />}
        </div>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")).render(<DevResidentShell />);
