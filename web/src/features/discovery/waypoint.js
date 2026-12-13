// Short label shared by a gym's list entry and its map marker: A–Z, then numbers.
export const waypoint = (index) => (index < 26 ? String.fromCharCode(65 + index) : String(index + 1));
