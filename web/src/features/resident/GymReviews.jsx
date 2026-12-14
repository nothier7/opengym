import React, { useEffect, useId, useRef, useState } from "react";
import { deleteReview, getGym, getReviews, postReview, updateReview } from "./api.js";
import { formatDate, useLoad } from "./useLoad.js";
import { PhotoPreview, hideOnError } from "../../photos.jsx";
import { Stars } from "./Stars.jsx";
import "../discovery/discovery.css";
import "./resident.css";

const RATING_WORDS = { 1: "Poor", 2: "Fair", 3: "Good", 4: "Very good", 5: "Excellent" };
const EMPTY = { rating: 0, comment: "", photo_url: null };

// Public reviews for one gym, with a form for signed-in residents. The signed-in
// resident (`userId`) can edit or delete the reviews they wrote.
// Route suggestion: /gyms/:gymId/reviews  →  <GymReviews gymId={Number(gymId)} />
export default function GymReviews({ gymId, canPost = true, userId = null }) {
  const gym = useLoad(() => getGym(gymId), [gymId]);
  const reviews = useLoad(() => getReviews(gymId, { resident: userId != null }), [gymId, userId], true);
  const listHeading = useRef(null);

  // Opening the edit form on the resident's own review from outside its list item.
  const [editMine, setEditMine] = useState(0);

  const visible = reviews.data?.filter((r) => !r.hidden) ?? [];
  const count = visible.length;
  // One review per gym (migration 005): once the resident has posted, the
  // form gives way to a link to their own review.
  const mine = userId == null ? null : reviews.data?.find((r) => r.user_id === userId) ?? null;
  const average = count ? visible.reduce((sum, r) => sum + r.rating, 0) / count : null;

  return (
    <section className="og-res-panel" aria-labelledby="og-reviews-title">
      <div className="og-res-intro">
        <p className="og-res-eyebrow">{gym.data?.name ?? "Gym reviews"}</p>
        <h1 id="og-reviews-title">Reviews</h1>
        {reviews.data && (
          average === null ? (
            <p className="og-res-muted">No public reviews yet.</p>
          ) : (
            <div className="og-res-summary">
              <span className="og-res-average">{average.toFixed(1)}</span>
              <div>
                <Stars value={Math.floor(average)} />
                <p className="og-res-muted og-res-small">
                  {count} {count === 1 ? "review" : "reviews"}
                </p>
              </div>
            </div>
          )
        )}
      </div>

      {canPost && mine && (
        <div className="og-res-section og-res-reviewed" role="status">
          {mine.hidden ? (
            <p><strong>Staff hid your review.</strong> You can still edit or delete it.
              Editing won’t make it public again.</p>
          ) : <p>
            <strong>You’ve reviewed this gym.</strong> Each resident gets one review per gym,
            so update yours if anything has changed.
          </p>}
          <button type="button" className="og-res-button-secondary" onClick={() => setEditMine((n) => n + 1)}>
            Edit your review
          </button>
        </div>
      )}
      {canPost && !mine && reviews.data && (
        <div className="og-res-section">
          <h2>Write a review</h2>
          <ReviewForm
            submitLabel="Post review"
            savingLabel="Posting…"
            successMessage="Thanks! Your review is posted."
            clearAfterSubmit
            onSubmit={async (body) => {
              try {
                await postReview(gymId, body);
              } catch (e) {
                // Posted from another tab or device: show the existing review instead.
                if (e.status === 409) reviews.reload();
                throw e;
              }
              reviews.reload();
            }}
          />
        </div>
      )}

      <div className="og-res-toolbar">
        <h2 className="og-res-small og-res-muted" ref={listHeading} tabIndex={-1}>
          {count ? "Most recent first" : "Reviews"}
        </h2>
        <button type="button" className="og-res-button-secondary" onClick={reviews.reload}>
          {reviews.loading && reviews.data ? "Refreshing…" : "Refresh"}
        </button>
      </div>

      {reviews.error && <p className="og-res-message og-res-error" role="alert">{reviews.error.message}</p>}
      {reviews.loading && !reviews.data && <p className="og-res-status" role="status">Loading reviews…</p>}

      <ul className="og-res-list">
        {reviews.data?.map((r) => (
          <ReviewItem
            key={r.review_id}
            review={r}
            mine={userId != null && r.user_id === userId}
            editSignal={r.user_id === userId ? editMine : 0}
            onChanged={() => reviews.reload()}
            onDeleted={() => {
              reviews.setData((rows) => rows.filter((row) => row.review_id !== r.review_id));
              listHeading.current?.focus();
              reviews.reload(true);
            }}
          />
        ))}
      </ul>
    </section>
  );
}

// One review. The author sees Edit and Delete; Delete asks for confirmation in
// place rather than in a browser dialog.
function ReviewItem({ review: r, mine, editSignal = 0, onChanged, onDeleted }) {
  const [mode, setMode] = useState("view"); // view | edit | delete
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const editButton = useRef(null);
  const name = r.reviewer_name ?? `User ${r.user_id}`;
  const titleId = useId();
  const item = useRef(null);

  // "Edit your review" above the list opens this form and brings it into view.
  useEffect(() => {
    if (!mine || !editSignal) return;
    setMode("edit");
    setError(null);
    requestAnimationFrame(() => item.current?.scrollIntoView({ block: "center", behavior: "smooth" }));
  }, [mine, editSignal]);

  // Return focus to Edit after leaving the form, so keyboard users keep their place.
  const back = () => {
    setMode("view");
    setError(null);
    requestAnimationFrame(() => editButton.current?.focus());
  };

  async function remove() {
    setBusy(true);
    setError(null);
    try {
      await deleteReview(r.review_id);
      onDeleted();
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  if (mode === "edit") {
    return (
      <li className="og-res-item og-res-editing" aria-labelledby={titleId} ref={item}>
        <h3 id={titleId} className="og-res-edit-title">Edit your review</h3>
        <ReviewForm
          initial={r}
          submitLabel="Save changes"
          savingLabel="Saving…"
          focusOnOpen
          onCancel={back}
          onSubmit={async (body) => {
            await updateReview(r.review_id, body);
            onChanged();
            back();
          }}
        />
      </li>
    );
  }

  return (
    <li className="og-res-item" ref={item}>
      <div className="og-res-item-head">
        <div className="og-res-person">
          <span className="og-res-avatar" aria-hidden="true">{name[0]}</span>
          <div>
            <strong>{name}{mine && <span className="og-res-you"> · You</span>}</strong>
            <span className="og-res-muted og-res-small">
              {formatDate(r.created_at)}
              {r.updated_at && (
                <span className="og-res-edited" title={`Edited ${formatDate(r.updated_at)}`}>
                  {" "}· Edited {formatDate(r.updated_at)}
                </span>
              )}
            </span>
          </div>
        </div>
        <Stars value={r.rating} />
      </div>
      {r.comment && <p className="og-res-body">{r.comment}</p>}
      {r.photo_url && (
        <a className="og-res-photo" data-photo href={r.photo_url}
          target="_blank" rel="noopener noreferrer">
          <img src={r.photo_url} alt={`Photo from ${name}’s review (opens in a new tab)`} loading="lazy"
            referrerPolicy="no-referrer" onError={hideOnError} />
        </a>
      )}
      {mine && mode === "view" && (
        <div className="og-res-own-actions">
          <button type="button" className="og-res-button-secondary" ref={editButton}
            onClick={() => setMode("edit")}>Edit</button>
          <button type="button" className="og-res-button-secondary"
            onClick={() => setMode("delete")}>Delete</button>
        </div>
      )}
      {mine && mode === "delete" && (
        <div className="og-res-confirm" role="group" aria-label="Delete your review">
          <p>Delete this review? This can’t be undone.</p>
          <div className="og-res-own-actions">
            <button type="button" className="og-res-button og-res-danger" disabled={busy}
              onClick={remove} autoFocus>{busy ? "Deleting…" : "Delete review"}</button>
            <button type="button" className="og-res-button-secondary" disabled={busy} onClick={back}>Keep it</button>
          </div>
        </div>
      )}
      {error && <p className="og-res-message og-res-error" role="alert">{error}</p>}
    </li>
  );
}

// The rating, comment and photo fields, shared by posting and editing.
function ReviewForm({
  initial = EMPTY, submitLabel, savingLabel, successMessage, clearAfterSubmit = false,
  focusOnOpen = false, onSubmit, onCancel,
}) {
  const [rating, setRating] = useState(initial.rating);
  const [hover, setHover] = useState(0);
  const [comment, setComment] = useState(initial.comment ?? "");
  const [photo, setPhoto] = useState(initial.photo_url ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [done, setDone] = useState(false);
  const form = useRef(null);
  const photoId = useId();
  const shown = hover || rating;

  useEffect(() => {
    // Start on the current rating, the first thing most edits change.
    if (!focusOnOpen) return;
    const stars = form.current?.querySelector('[role="radiogroup"]');
    (stars?.querySelector('[aria-checked="true"]') ?? stars?.querySelector("button"))?.focus();
  }, [focusOnOpen]);

  async function submit(event) {
    event.preventDefault();
    if (!rating) {
      setError("Pick a rating from 1 to 5.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onSubmit({ rating, comment, photo_url: photo.trim() || null });
      if (clearAfterSubmit) {
        setRating(0);
        setComment("");
        setPhoto("");
      }
      setDone(true);
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  }

  const edit = (fn) => (value) => { fn(value); setDone(false); setError(null); };

  return (
    <form className="og-res-form" onSubmit={submit} ref={form}>
      <fieldset className="og-res-field">
        <legend>Your rating</legend>
        <div className="og-res-stars-input" role="radiogroup" aria-label="Rating"
          onMouseLeave={() => setHover(0)}>
          {[1, 2, 3, 4, 5].map((n) => (
            <button
              key={n}
              type="button"
              role="radio"
              aria-checked={rating === n}
              aria-label={`${n} star${n > 1 ? "s" : ""}, ${RATING_WORDS[n]}`}
              className={n <= shown ? "og-res-star on" : "og-res-star"}
              onMouseEnter={() => setHover(n)}
              onClick={() => edit(setRating)(n)}
            >
              ★
            </button>
          ))}
          <span className="og-res-rating-word" aria-hidden="true">{RATING_WORDS[shown] ?? ""}</span>
        </div>
      </fieldset>
      <label className="og-res-field">
        <span className="og-res-label">Comment (optional)</span>
        <textarea
          value={comment}
          maxLength={1000}
          placeholder="How was the equipment? Anything other visitors should know?"
          onChange={(e) => edit(setComment)(e.target.value)}
        />
        <span className="og-res-hint"><span /> <span>{comment.length}/1000</span></span>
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
          A direct link to an image file, starting with https://. Everyone who reads reviews will see it.
        </span>
      </div>
      <PhotoPreview url={photo} className="og-res-photo-preview" messageClassName="og-res-hint" />
      {error && <p className="og-res-message og-res-error" role="alert">{error}</p>}
      {done && successMessage && <p className="og-res-message og-res-success" role="status">{successMessage}</p>}
      <div className="og-res-actions">
        <button type="submit" className="og-res-button" disabled={saving}>
          {saving ? savingLabel : submitLabel}
        </button>
        {onCancel && (
          <button type="button" className="og-res-button-secondary" disabled={saving} onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}
