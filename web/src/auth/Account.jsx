import React, { useState } from 'react';
import { request, setSession } from './session.js';
import { validationMessage } from '../validationMessage.js';

const LABELS = {
  first_name: 'First name', last_name: 'Last name',
  current_password: 'Current password', new_password: 'New password',
};

function errorMessage(error, fallback) {
  if (error.status === 403) return error.detail || fallback;
  if (error.status === 422) return validationMessage(error.detail, LABELS);
  return fallback;
}

// Account settings for any signed-in user: name and password. Email and role
// are shown but can't be changed here.
export function Account({ user, onUserChange }) {
  return <main className="og-login og-account og-res-panel">
    <h1>Your account</h1>
    <p className="og-login-lede">
      Signed in as <strong>{user.email}</strong>
      {user.role === 'staff' ? ' · Municipal staff' : ' · Resident'}
    </p>
    <NameForm user={user} onUserChange={onUserChange} />
    <PasswordForm />
  </main>;
}

function NameForm({ user, onUserChange }) {
  const [status, setStatus] = useState({ busy: false, error: '', saved: false });
  async function submit(event) {
    event.preventDefault();
    setStatus({ busy: true, error: '', saved: false });
    const values = Object.fromEntries(new FormData(event.currentTarget));
    try {
      onUserChange(await request('/me', values, 'PATCH'));
      setStatus({ busy: false, error: '', saved: true });
    } catch (err) {
      setStatus({ busy: false, error: errorMessage(err, 'Your name couldn’t be saved. Try again.'), saved: false });
    }
  }
  const touched = () => status.saved || status.error ? setStatus({ ...status, error: '', saved: false }) : null;
  return <section aria-labelledby="account-name">
    <h2 id="account-name">Name</h2>
    <form onSubmit={submit} onChange={touched}>
      <div className="og-login-pair">
        <label>First name<input name="first_name" autoComplete="given-name" maxLength={60} required
          defaultValue={user.first_name} /></label>
        <label>Last name<input name="last_name" autoComplete="family-name" maxLength={60} required
          defaultValue={user.last_name} /></label>
      </div>
      {status.error && <p role="alert">{status.error}</p>}
      {status.saved && <p role="status" className="og-account-saved">Your name is saved.</p>}
      <button className="button-primary" disabled={status.busy}>{status.busy ? 'Saving…' : 'Save name'}</button>
    </form>
  </section>;
}

function PasswordForm() {
  const [status, setStatus] = useState({ busy: false, error: '', saved: false });
  async function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    if (values.new_password !== values.confirm_password) {
      setStatus({ busy: false, error: 'The new passwords don’t match.', saved: false });
      return;
    }
    setStatus({ busy: true, error: '', saved: false });
    try {
      const { access_token } = await request('/me/password', {
        current_password: values.current_password, new_password: values.new_password,
      });
      // The old token no longer works anywhere; this tab carries on with the new one.
      setSession(access_token);
      form.reset();
      setStatus({ busy: false, error: '', saved: true });
    } catch (err) {
      setStatus({ busy: false, error: errorMessage(err, 'Your password couldn’t be changed. Try again.'), saved: false });
    }
  }
  return <section aria-labelledby="account-password">
    <h2 id="account-password">Password</h2>
    <form onSubmit={submit}>
      <label>Current password<input name="current_password" type="password" autoComplete="current-password" required /></label>
      <label>New password
        <input name="new_password" type="password" autoComplete="new-password" minLength={8} maxLength={128}
          aria-describedby="account-password-hint" required />
        <small id="account-password-hint">At least 8 characters. You’ll stay signed in here; other devices and tabs are signed out.</small>
      </label>
      <label>Confirm new password
        <input name="confirm_password" type="password" autoComplete="new-password" minLength={8} maxLength={128} required />
      </label>
      {status.error && <p role="alert">{status.error}</p>}
      {status.saved && <p role="status" className="og-account-saved">Password changed. Other sessions are signed out.</p>}
      <button className="button-primary" disabled={status.busy}>{status.busy ? 'Changing…' : 'Change password'}</button>
    </form>
  </section>;
}
