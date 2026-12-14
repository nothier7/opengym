import React, { useEffect, useState } from 'react';
import { listStaffReviews, setReviewHidden } from './staffApi.js';
import '../discovery/discovery.css';
import './staff.css';

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' });
const formatDate = (value) => dateFormat.format(new Date(value));
const VIEWS = { visible: 'Visible', hidden: 'Hidden' };

function errorMessage(error, hiding) {
  if (error.status === 403) return 'Only staff for this gym’s municipality can moderate its reviews.';
  if (error.status === 404) return 'This review is no longer at one of your gyms.';
  if (error.status === 409) return hiding ? 'This review was already hidden.' : 'This review is already visible.';
  return 'The change couldn’t be saved. Try again.';
}

function ReviewCard({ review, onChanged, onStale }) {
  const hidden = review.hidden_at !== null;
  const [confirming, setConfirming] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(null);

  async function toggle() {
    setPending(true);
    setError(null);
    try {
      onChanged(await setReviewHidden(review.review_id, !hidden));
    } catch (failure) {
      setConfirming(false);
      if (failure.status === 404 || failure.status === 409) onStale(errorMessage(failure, !hidden));
      else setError(errorMessage(failure, !hidden));
    } finally {
      setPending(false);
    }
  }

  return (
    <li className={hidden ? 'request-card review-hidden' : 'request-card'}>
      <div className="request-heading">
        <div>
          <h3>
            <span aria-label={`${review.rating} out of 5 stars`}>
              {'★'.repeat(review.rating)}{'☆'.repeat(5 - review.rating)}
            </span>{' '}
            {review.reviewer_name}
          </h3>
          <p className="muted">{review.gym_name}</p>
        </div>
        {hidden && <span className="status-badge status-hidden">Hidden</span>}
      </div>
      <p className="request-description">{review.comment || <em>No comment.</em>}</p>
      <p className="request-meta">
        Review #{review.review_id} · Posted {formatDate(review.created_at)}
        {review.updated_at && <> · Edited {formatDate(review.updated_at)}</>}
        {hidden && <> · Hidden by {review.hidden_by_name} {formatDate(review.hidden_at)}</>}
      </p>
      {error && <p className="request-error" role="alert">{error}</p>}
      <div className="request-actions">
        {confirming ? (
          <>
            <span>
              {hidden
                ? 'Show this review again? It returns to the gym page and its rating.'
                : 'Hide this review? Residents won’t see it, and it won’t count toward the gym’s rating.'}
            </span>
            <button type="button" className="button-primary" onClick={toggle} disabled={pending}>
              {pending ? 'Saving…' : 'Confirm'}
            </button>
            <button type="button" className="button-secondary"
              onClick={() => setConfirming(false)} disabled={pending}>
              Cancel
            </button>
          </>
        ) : (
          <button type="button" className={hidden ? 'button-secondary' : 'button-primary'}
            onClick={() => setConfirming(true)}>
            {hidden ? 'Show review' : 'Hide review'}
          </button>
        )}
      </div>
    </li>
  );
}

export function StaffReviewsPage({ header }) {
  const [reviews, setReviews] = useState(null);
  const [loadError, setLoadError] = useState(false);
  const [view, setView] = useState('visible');
  const [notice, setNotice] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(false);
    listStaffReviews(controller.signal).then((rows) => {
      if (!controller.signal.aborted) setReviews(rows);
    }).catch(() => {
      if (!controller.signal.aborted) setLoadError(true);
    });
    return () => controller.abort();
  }, [reloadKey]);

  function handleChanged(updated) {
    setReviews((rows) => rows.map((row) => (row.review_id === updated.review_id ? updated : row)));
    setNotice(updated.hidden_at
      ? `Review #${updated.review_id} hidden. It’s now under Hidden.`
      : `Review #${updated.review_id} is visible again.`);
    setReloadKey((key) => key + 1);
  }

  function handleStale(message) {
    setNotice(message);
    setReloadKey((key) => key + 1);
  }

  const counts = { visible: 0, hidden: 0 };
  for (const row of reviews ?? []) counts[row.hidden_at ? 'hidden' : 'visible'] += 1;
  const visible = (reviews ?? []).filter((row) => (row.hidden_at ? 'hidden' : 'visible') === view);

  return (
    <>
      {header}
      <main className="staff" id="staff-reviews" tabIndex={-1}>
        <section className="staff-panel" aria-labelledby="reviews-title">
          <div className="staff-intro">
            <h1 id="reviews-title">Reviews</h1>
            <p className="muted">Resident reviews at your municipality’s gyms. Hide reviews that are
              abusive, off-topic or spam. Hidden reviews stay on record.</p>
          </div>
          <div className="staff-toolbar">
            <div className="view-switch" role="group" aria-label="Show reviews">
              {Object.keys(VIEWS).map((name) => (
                <button key={name} type="button" aria-pressed={view === name}
                  onClick={() => setView(name)}>
                  {VIEWS[name]}
                  {reviews && <span className="count">{counts[name]}</span>}
                </button>
              ))}
            </div>
            <button type="button" className="button-secondary"
              onClick={() => setReloadKey((key) => key + 1)}>
              Refresh
            </button>
          </div>
          <p className={notice ? 'notice' : 'visually-hidden'} role="status">{notice}</p>
          {loadError && <p role="alert">Reviews couldn’t load. Select Refresh to try again.</p>}
          {!reviews && !loadError && <p role="status">Loading reviews…</p>}
          {reviews && !visible.length && (
            <p className="empty" role="status">
              {view === 'visible' ? 'No visible reviews at your gyms.' : 'No hidden reviews.'}
            </p>
          )}
          <ul className="request-list">
            {visible.map((row) => (
              <ReviewCard key={`${row.review_id}-${row.hidden_at}`} review={row}
                onChanged={handleChanged} onStale={handleStale} />
            ))}
          </ul>
        </section>
      </main>
    </>
  );
}
