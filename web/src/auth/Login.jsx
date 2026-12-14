import React, { useState } from 'react';
import { request, setSession } from './session.js';

const rehearsal = import.meta.env.VITE_REHEARSAL === '1';
const DEMO_ACCOUNTS = [
  ['maya.brooks@example.test', 'Maya Brooks · Resident'],
  ['evan.reed@example.test', 'Evan Reed · Resident'],
  ['sam.patel@example.test', 'Sam Patel · NYC Parks staff'],
];

export function Login({ onLogin, onCreateAccount }) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  // In rehearsal, an empty choice means "type another email", e.g. a new sign-up.
  const [demoEmail, setDemoEmail] = useState(rehearsal ? DEMO_ACCOUNTS[0][0] : '');
  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    const values = Object.fromEntries(new FormData(event.currentTarget));
    if (demoEmail) values.email = demoEmail;
    const remember = values.remember === 'on';
    try {
      const { access_token } = await request('/auth/login', { ...values, remember });
      setSession(access_token, remember);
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
      {rehearsal &&
        <label>Rehearsal account
          <select value={demoEmail} onChange={(event) => setDemoEmail(event.target.value)}>
            {DEMO_ACCOUNTS.map(([email, label]) => <option key={email} value={email}>{label}</option>)}
            <option value="">Another account…</option>
          </select>
        </label>}
      {!demoEmail &&
        <label>Email<input name="email" type="email" autoComplete="username" required /></label>}
      <label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
      <label className="og-login-check">
        <input name="remember" type="checkbox" aria-describedby="login-remember-hint" />
        <span>Keep me signed in</span>
        <small id="login-remember-hint">For 30 days on this device. Skip this on a shared computer.</small>
      </label>
      {error && <p role="alert">{error}</p>}
      <button className="button-primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
    </form>
    <p className="og-login-switch">New to OpenGym? <a href="#/signup" onClick={onCreateAccount}>Create an account</a></p>
  </main>;
}
