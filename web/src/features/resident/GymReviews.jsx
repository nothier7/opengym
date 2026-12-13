import React, { useState } from "react";
import { getGym, getReviews, postReview } from "./api.js";
import { formatDate, useLoad } from "./useLoad.js";
import { PhotoPreview, hideOnError } from "../../photos.jsx";
import "../discovery/discovery.css";
import "./resident.css";

const RATING_WORDS = { 1: "Poor", 2: "Fair", 3: "Good", 4: "Very good", 5: "Excellent" };

// Public reviews for one gym, with a form for signed-in residents.
// Route suggestion: /gyms/:gymId/reviews  →  <GymReviews gymId={Number(gymId)} />
export default function GymReviews({ gymId, canPost = true }) {
  const gym = useLoad(() => getGym(gymId), [gymId]);
  const reviews = useLoad(() => getReviews(gymId), [gymId], true);

  const count = reviews.data?.length ?? 0;
  const average = count ? reviews.data.reduce((sum, r) => sum + r.rating, 0) / count : null;

  return (
    <section className="og-res-panel" aria-labelledby="og-reviews-title">
      <div className="og-res-intro">
        <p className="og-res-eyebrow">{gym.data?.name ?? "Gym reviews"}</p>
        <h1 id="og-reviews-title">Reviews</h1>
        {reviews.data && (
          average === null ? (
            <p className="og-res-muted">No reviews yet. Be the first to post one.</p>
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

      {canPost && (
        <ReviewForm
          gymId={gymId}
          onCreated={() => reviews.reload()}
        />
      )}

      <div className="og-res-toolbar">
        <h2 className="og-res-small og-res-muted">
          {count ? "Most recent first" : "Reviews"}
        </h2>
        <button type="button" className="og-res-button-secondary" onClick={reviews.reload}>
          {reviews.loading && reviews.data ? "Refreshing…" : "Refresh"}
        </button>
      </div>

      {reviews.error && <p className="og-res-message og-res-error" role="alert">{reviews.error.message}</p>}
      {reviews.loading && !reviews.data && <p className="og-res-status" role="status">Loading reviews…</p>}

      <ul className="og-res-list">
        {reviews.data?.map((r) => {
          const name = r.reviewer_name ?? `User ${r.user_id}`;
          return (
            <li key={r.review_id} className="og-res-item">
              <div className="og-res-item-head">
                <div className="og-res-person">
                  <span className="og-res-avatar" aria-hidden="true">{name[0]}</span>
                  <div>
                    <strong>{name}</strong>
                    <span className="og-res-muted og-res-small">{formatDate(r.created_at)}</span>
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
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function ReviewForm({ gymId, onCreated }) {
  const [rating, setRating] = useState(0);
  const [hover, setHover] = useState(0);
  const [comment, setComment] = useState("");
  const [photo, setPhoto] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [posted, setPosted] = useState(false);
  const shown = hover || rating;

  async function submit(event) {
    event.preventDefault();
    if (!rating) {
      setError("Pick a rating from 1 to 5.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      onCreated(await postReview(gymId, { rating, comment, photo_url: photo.trim() || null }));
      setRating(0);
      setComment("");
      setPhoto("");
      setPosted(true);
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  }

  const edit = (fn) => (value) => { fn(value); setPosted(false); setError(null); };

  return (
    <div className="og-res-section">
      <h2>Write a review</h2>
      <form className="og-res-form" onSubmit={submit}>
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
          <label className="og-res-label" htmlFor="og-review-photo">Photo link (optional)</label>
          <input
            id="og-review-photo"
            type="url"
            value={photo}
            maxLength={2048}
            placeholder="https://…"
            aria-describedby="og-review-photo-hint"
            onChange={(e) => edit(setPhoto)(e.target.value)}
          />
          <span className="og-res-hint" id="og-review-photo-hint">
            A direct link to an image file, starting with https://. Everyone who reads reviews will see it.
          </span>
        </div>
        <PhotoPreview url={photo} className="og-res-photo-preview" messageClassName="og-res-hint" />
        {error && <p className="og-res-message og-res-error" role="alert">{error}</p>}
        {posted && <p className="og-res-message og-res-success" role="status">Thanks! Your review is posted.</p>}
        <div className="og-res-actions">
          <button type="submit" className="og-res-button" disabled={saving}>
            {saving ? "Posting…" : "Post review"}
          </button>
        </div>
      </form>
    </div>
  );
}

function Stars({ value }) {
  return (
    <span className="og-res-stars" role="img" aria-label={`${value} out of 5 stars`}>
      {"★".repeat(value)}
      <span className="og-res-stars-off">{"★".repeat(5 - value)}</span>
    </span>
  );
}
