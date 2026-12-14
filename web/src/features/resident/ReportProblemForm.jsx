import React, { useId, useState } from "react";
import { getGym, postMaintenanceRequest } from "./api.js";
import { useLoad } from "./useLoad.js";
import { PhotoPreview } from "../../photos.jsx";
import "../discovery/discovery.css";
import "./resident.css";

// Maintenance report for one gym. The choices come from the gym's own
// equipment, so residents can only report equipment the gym actually has.
// Route suggestion: /gyms/:gymId/report  →  <ReportProblemForm gymId={Number(gymId)} />
export default function ReportProblemForm({ gymId, onSubmitted, myRequestsHref = "/me/requests" }) {
  const gym = useLoad(() => getGym(gymId), [gymId]);
  const [equipmentId, setEquipmentId] = useState("");
  const [description, setDescription] = useState("");
  const [photo, setPhoto] = useState("");
  const photoId = useId();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [created, setCreated] = useState(null);

  async function submit(event) {
    event.preventDefault();
    if (!equipmentId) return setError("Choose the equipment that has the problem.");
    if (!description.trim()) return setError("Describe the problem.");
    setSaving(true);
    setError(null);
    try {
      const row = await postMaintenanceRequest({
        gym_id: gymId,
        equipment_type_id: Number(equipmentId),
        description,
        photo_url: photo.trim() || null,
      });
      setCreated(row);
      setEquipmentId("");
      setDescription("");
      setPhoto("");
      onSubmitted?.(row);
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  }

  // Quantity 0 means out of service; migration 004 also rejects these on the server.
  const reportable = gym.data?.equipment.filter((e) => e.quantity > 0) ?? [];
  const edit = (fn) => (value) => { fn(value); setCreated(null); setError(null); };

  return (
    <section className="og-res-panel" aria-labelledby="og-report-title">
      <div className="og-res-intro">
        <p className="og-res-eyebrow">{gym.data?.name ?? "Maintenance"}</p>
        <h1 id="og-report-title">Report a problem</h1>
        <p className="og-res-muted">
          Tell the parks department what's broken. Staff see your report in their queue,
          and you can follow its status under My reports.
        </p>
      </div>

      {created && (
        <p className="og-res-message og-res-success" role="status">
          Report #{created.request_id} sent for the {created.equipment_name.toLowerCase()}.{" "}
          <a href={myRequestsHref}>Track your reports</a>
        </p>
      )}
      {gym.error && <p className="og-res-message og-res-error" role="alert">{gym.error.message}</p>}
      {!gym.data && !gym.error && <p className="og-res-status" role="status">Loading equipment…</p>}

      {gym.data && (
        <div className="og-res-section">
          <form className="og-res-form" onSubmit={submit}>
            <fieldset className="og-res-field">
              <legend>Which equipment?</legend>
              {reportable.length ? (
                <div className="og-res-options">
                  {reportable.map((e) => (
                    <label key={e.equipment_type_id} className="og-res-option">
                      <input
                        type="radio"
                        name="og-res-equipment"
                        value={e.equipment_type_id}
                        checked={equipmentId === String(e.equipment_type_id)}
                        onChange={(ev) => edit(setEquipmentId)(ev.target.value)}
                      />
                      <strong>{e.name}</strong>
                      <span>{e.quantity} at this gym · {e.condition_status}</span>
                    </label>
                  ))}
                </div>
              ) : (
                <p className="og-res-muted">
                  {gym.data.equipment.length
                    ? "All equipment at this gym is out of service."
                    : "This gym has no equipment listed yet."}
                </p>
              )}
            </fieldset>
            <label className="og-res-field">
              <span className="og-res-label">What's wrong?</span>
              <textarea
                value={description}
                maxLength={1000}
                placeholder="For example: the left bar wobbles when you put weight on it."
                onChange={(e) => edit(setDescription)(e.target.value)}
              />
              <span className="og-res-hint">
                <span>Say where it is and what happens.</span>
                <span>{description.length}/1000</span>
              </span>
            </label>
            <div className="og-res-field">
              <label className="og-res-label" htmlFor={photoId}>Photo link (optional)</label>
              <input
                id={photoId}
                type="url"
                value={photo}
                maxLength={2048}
                placeholder="https://…"
                aria-describedby={photoId + "-hint"}
                onChange={(e) => edit(setPhoto)(e.target.value)}
              />
              <span className="og-res-hint" id={photoId + "-hint"}>
                A direct link to a photo of the problem, starting with https://. Staff will see it with your report.
              </span>
            </div>
            <PhotoPreview url={photo} className="og-res-photo-preview" messageClassName="og-res-hint" />
            {error && <p className="og-res-message og-res-error" role="alert">{error}</p>}
            <div className="og-res-actions">
              <button type="submit" className="og-res-button" disabled={saving}>
                {saving ? "Sending…" : "Send report"}
              </button>
            </div>
          </form>
        </div>
      )}
    </section>
  );
}
