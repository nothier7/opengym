import React from "react";
import { getReviews } from "./api.js";
import { useLoad } from "./useLoad.js";
import { Stars } from "./Stars.jsx";
import "./resident.css";

const SHOWN = 3;

const shortDate = (iso) => new Date(iso).toLocaleDateString(undefined, {
  month: "short", day: "numeric", year: "numeric",
});

// The newest reviews for the gym details panel. It asks for one more than it
// shows, so it knows whether "See all reviews" leads anywhere new without
// relying on a count that may be older than the reviews themselves.
// `href` is the full reviews page, or null where that route doesn't exist.
export default function RecentReviews({ gymId, href }) {
  const reviews = useLoad(() => getReviews(gymId, { limit: SHOWN + 1 }), [gymId]);
  const rows = reviews.data ?? [];
  const more = rows.length > SHOWN;

  return (
    <section className="og-recent" aria-labelledby={`og-recent-${gymId}`}>
      <h3 id={`og-recent-${gymId}`}>Recent reviews</h3>
      {reviews.loading && !reviews.data && <p className="muted" role="status">Loading reviews…</p>}
      {reviews.error && <p className="muted">Reviews couldn’t load right now.</p>}
      {reviews.data && !rows.length && <p className="muted">No reviews yet.</p>}
      {rows.length > 0 && (
        <ul>
          {rows.slice(0, SHOWN).map((r) => (
            <li key={r.review_id}>
              <p className="og-recent-head">
                <Stars value={r.rating} />
                <span>{r.reviewer_name ?? "A resident"} · <time dateTime={r.created_at}>{shortDate(r.created_at)}</time></span>
              </p>
              {r.comment && <p className="og-recent-comment">{r.comment}</p>}
              {r.photo_url && <p className="og-recent-photo">Includes a photo</p>}
            </li>
          ))}
        </ul>
      )}
      {href && more && <a className="og-recent-more" href={href}>See all reviews</a>}
    </section>
  );
}
