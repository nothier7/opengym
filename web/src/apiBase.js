const base = import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '');
export const apiBase = base === 'same-origin' ? window.location.origin : base;
