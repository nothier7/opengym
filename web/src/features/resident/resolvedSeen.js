// Which resolved reports a resident has already seen, kept in this browser per
// account. "Seen" is the newest resolution time the resident has looked at,
// taken from the server's timestamps so the device clock doesn't matter.
//
// The first time an account is seen on a device, everything already resolved
// counts as seen, so old reports don't all show up as new.

export const REPORTS_SEEN = "opengym:reports-seen";
const key = (userId) => `og.reportsSeen.${userId}`;

const resolvedTimes = (rows) => rows.filter((r) => r.resolved_at).map((r) => Date.parse(r.resolved_at));

function read(userId) {
  try {
    const value = localStorage.getItem(key(userId));
    return value === null ? null : Number(value);
  } catch {
    return null;
  }
}

function write(userId, time) {
  try {
    localStorage.setItem(key(userId), String(time));
  } catch {
    /* Private mode or storage full: the badge just can't remember. */
  }
}

// The seen mark for this account, starting it from `rows` if there is none yet.
export function seenMark(userId, rows) {
  const stored = read(userId);
  if (stored !== null && !Number.isNaN(stored)) return stored;
  const start = Math.max(0, ...resolvedTimes(rows));
  write(userId, start);
  return start;
}

export const isNewlyResolved = (row, mark) => Boolean(row.resolved_at) && Date.parse(row.resolved_at) > mark;

export const countNewlyResolved = (rows, mark) => rows.filter((r) => isNewlyResolved(r, mark)).length;

// Called when the resident looks at their reports: everything shown is now seen.
// Tells the header badge only when something new was seen, since My reports
// calls this on every refresh.
export function markSeen(userId, rows) {
  const before = seenMark(userId, rows);
  const newest = Math.max(before, ...resolvedTimes(rows));
  if (newest === before) return;
  write(userId, newest);
  window.dispatchEvent(new Event(REPORTS_SEEN));
}
