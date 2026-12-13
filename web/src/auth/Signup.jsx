import React, { useState } from 'react';
import { request, setSession } from './session.js';
import { validationMessage } from '../validationMessage.js';

const LABELS = { first_name: 'First name', last_name: 'Last name', email: 'Email', password: 'Password' };

function errorMessage(error) {
  if (error.status === 409) return 'An account with that email already exists. Sign in instead.';
  if (error.status === 422) return validationMessage(error.detail, LABELS);
  return 'Your account couldn’t be created. Try again.';
}

// Residents only: the server always creates a resident account.
// Municipal staff accounts are set up with their city, not here.
export function Signup({ onLogin, signInHref = '#/login' }) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    const values = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const { access_token } = await request('/auth/register', values);
      setSession(access_token);
      onLogin(await request('/me'));
    } catch (err) {
      setSession(null);
      setError(errorMessage(err));
      setBusy(false);
    }
  }
  return <main className="og-login og-res-panel">
    <h1>Create an account</h1>
    <p className="og-login-lede">Post reviews and report broken equipment. Municipal staff accounts are set up by their city.</p>
    <form onSubmit={submit}>
      <div className="og-login-pair">
        <label>First name<input name="first_name" autoComplete="given-name" maxLength={60} required /></label>
        <label>Last name<input name="last_name" autoComplete="family-name" maxLength={60} required /></label>
      </div>
      <label>Email<input name="email" type="email" autoComplete="email" maxLength={254} required /></label>
      <label>Password
        <input name="password" type="password" autoComplete="new-password" minLength={8} maxLength={128}
          aria-describedby="signup-password-hint" required />
        <small id="signup-password-hint">At least 8 characters.</small>
      </label>
      {error && <p role="alert">{error}</p>}
      <button className="button-primary" disabled={busy}>{busy ? 'Creating account…' : 'Create account'}</button>
    </form>
    <p className="og-login-switch">Already have an account? <a href={signInHref}>Sign in</a></p>
  </main>;
}
