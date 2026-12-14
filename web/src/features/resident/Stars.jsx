import React from "react";

// A read-only 1–5 star rating, announced as one phrase.
export function Stars({ value }) {
  return (
    <span className="og-res-stars" role="img" aria-label={`${value} out of 5 stars`}>
      {"★".repeat(value)}
      <span className="og-res-stars-off">{"★".repeat(5 - value)}</span>
    </span>
  );
}
