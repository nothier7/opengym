import React, { useState } from 'react';
import { request, setSession } from './session.js';

export function Login({ onLogin }) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    const values = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const { access_token } = await request('/auth/login', values);
      setSession(access_token);
      onLogin(await request('/me'));
    } catch (err) {
      setSession(null);
      setError(err.message);
      setBusy(false);
    }
  }
  return <main className="og-login og-res-panel">
    <h1>Sign in</h1>
    <form onSubmit={submit}>
      {import.meta.env.VITE_REHEARSAL === '1' ?
        <label>Rehearsal account
          <select name="email">
            <option value="maya.brooks@example.test">Maya Brooks · Resident</option>
            <option value="evan.reed@example.test">Evan Reed · Resident</option>
            <option value="sam.patel@example.test">Sam Patel · NYC Parks staff</option>
          </select>
        </label> :
        <label>Email<input name="email" type="email" autoComplete="username" required /></label>}
      <label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
      {error && <p role="alert">{error}</p>}
      <button className="button-primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
    </form>
  </main>;
}
