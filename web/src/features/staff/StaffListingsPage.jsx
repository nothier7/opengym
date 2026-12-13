import React, { useEffect, useState } from 'react';
import { listStaffGyms, registerGym, updateGym } from './staffApi.js';
import { LocationPicker, point } from './LocationPicker.jsx';
import { validationMessage } from '../../validationMessage.js';
import '../discovery/discovery.css';
import './staff.css';

const NEW = 'new';
const FIELDS = ['name', 'address', 'latitude', 'longitude', 'accessibility_info', 'photo_url'];
const LABELS = {
  name: 'Name', address: 'Address', latitude: 'Latitude', longitude: 'Longitude',
  accessibility_info: 'Accessibility', photo_url: 'Photo link',
};

function formValues(gym) {
  if (!gym) return Object.fromEntries(FIELDS.map((field) => [field, '']));
  return Object.fromEntries(FIELDS.map((field) => [field, gym[field] == null ? '' : String(gym[field])]));
}

function isPhotoLink(value) {
  try {
    return ['http:', 'https:'].includes(new URL(value).protocol);
  } catch {
    return false;
  }
}

function errorMessage(error) {
  if (error.status === 403) return 'Only municipal staff can change gym listings.';
  if (error.status === 404) return 'That gym isn’t managed by your municipality.';
  if (error.status === 422) return validationMessage(error.detail, LABELS);
  return 'The listing couldn’t be saved. Try again.';
}

function toRequest(values) {
  return Object.fromEntries(Object.entries(values).map(([field, value]) => {
    if (field === 'latitude' || field === 'longitude') return [field, Number(value)];
    if (field === 'photo_url') return [field, value.trim() || null];
    return [field, value];
  }));
}

function GymForm({ gym, center, onSaved }) {
  const original = formValues(gym);
  const [values, setValues] = useState(original);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(null);
  const changes = Object.fromEntries(
    Object.entries(values).filter(([field, value]) => !gym || value !== original[field]),
  );
  const dirty = Object.keys(changes).length > 0;
  const id = gym ? `gym-${gym.gym_id}` : 'new-gym';
  const field = (name) => ({
    id: `${id}-${name}`,
    name,
    value: values[name],
    onChange: (event) => setValues((current) => ({ ...current, [name]: event.target.value })),
  });

  async function submit(event) {
    event.preventDefault();
    if (!point(values.latitude, values.longitude)) {
      setError('Place the gym on the map, or enter its latitude and longitude.');
      return;
    }
    setPending(true);
    setError(null);
    try {
      const body = toRequest(changes);
      onSaved(gym ? await updateGym(gym.gym_id, body) : await registerGym(body), gym ? 'saved' : 'registered');
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <form className="listing-form" onSubmit={submit} aria-label={gym ? `Edit ${gym.name}` : 'Register a gym'}>
      <label htmlFor={`${id}-name`}>Name
        <input {...field('name')} maxLength={120} required />
      </label>
      <label htmlFor={`${id}-address`}>Address
        <input {...field('address')} maxLength={200} autoComplete="off" required />
      </label>
      <fieldset>
        <legend>Map location</legend>
        <p className="request-meta">Click the map or drag the pin to where the equipment is. You can also type the coordinates.</p>
        <LocationPicker latitude={values.latitude} longitude={values.longitude} center={center}
          label="Choose the gym’s location"
          onPick={(latitude, longitude) => setValues((current) => ({
            ...current, latitude: String(latitude), longitude: String(longitude),
          }))} />
        <div className="listing-coords">
          <label htmlFor={`${id}-latitude`}>Latitude
            <input {...field('latitude')} type="number" step="any" min="-90" max="90" required />
          </label>
          <label htmlFor={`${id}-longitude`}>Longitude
            <input {...field('longitude')} type="number" step="any" min="-180" max="180" required />
          </label>
        </div>
      </fieldset>
      <label htmlFor={`${id}-accessibility_info`}>Accessibility
        <textarea {...field('accessibility_info')} rows={3} maxLength={1000}
          placeholder="Step-free route, surface, benches, nearby restrooms…" />
      </label>
      <label htmlFor={`${id}-photo_url`}>Photo link
        <input {...field('photo_url')} type="url" maxLength={2048} placeholder="https://…"
          aria-describedby={`${id}-photo-hint`} />
        <small id={`${id}-photo-hint`}>A link to an image that’s already online. Leave blank for no photo.</small>
      </label>
      {isPhotoLink(values.photo_url) &&
        <img key={values.photo_url} className="listing-photo" src={values.photo_url} alt="Photo preview"
          referrerPolicy="no-referrer" onError={(event) => { event.currentTarget.hidden = true; }} />}
      {error && <p className="request-error" role="alert">{error}</p>}
      <div className="listing-actions">
        {gym && <button type="button" className="button-secondary" disabled={!dirty || pending}
          onClick={() => { setValues(original); setError(null); }}>Undo changes</button>}
        <button type="submit" className="button-primary" disabled={pending || (gym && !dirty)}>
          {pending ? 'Saving…' : gym ? 'Save changes' : 'Register gym'}
        </button>
      </div>
    </form>
  );
}

export function StaffListingsPage({ header }) {
  const [gyms, setGyms] = useState(null);
  const [selected, setSelected] = useState(null);
  const [loadError, setLoadError] = useState(false);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    listStaffGyms(controller.signal)
      .then((rows) => {
        if (controller.signal.aborted) return;
        setGyms(rows);
        setSelected(rows[0]?.gym_id ?? NEW);
      })
      .catch(() => { if (!controller.signal.aborted) setLoadError(true); });
    return () => controller.abort();
  }, []);

  const gym = gyms?.find((g) => g.gym_id === selected) ?? null;
  // New gyms start the map where this municipality's gyms already are.
  const center = gyms?.length
    ? [gyms[0].latitude, gyms[0].longitude]
    : undefined;

  function saved(listing, verb) {
    setGyms((current) => {
      const existing = current.find((g) => g.gym_id === listing.gym_id);
      const row = { equipment: [], ...existing, ...listing };
      return existing ? current.map((g) => (g === existing ? row : g)) : [...current, row];
    });
    setSelected(listing.gym_id);
    setNotice(verb === 'registered'
      ? <>{listing.name} is registered and now appears on the map. <a href="#/equipment">Add its equipment</a> so residents can report problems.</>
      : `${listing.name} saved.`);
  }

  return (
    <>
      {header}
      <main className="staff" id="staff-listings" tabIndex={-1}>
        <section className="staff-panel" aria-labelledby="listings-title">
          <div className="staff-intro">
            <h1 id="listings-title">Gym listings</h1>
            <p className="muted">Register gyms in your municipality and keep their details current.
              Residents see these on the map.</p>
          </div>
          {gyms && (
            <div className="staff-toolbar">
              {gyms.length > 0 && (
                <label className="listing-choice" htmlFor="listing-gym">Gym
                  <select id="listing-gym" value={selected === NEW ? '' : selected}
                    onChange={(event) => { setSelected(Number(event.target.value)); setNotice(null); }}>
                    {selected === NEW && <option value="">New gym</option>}
                    {gyms.map((g) => <option key={g.gym_id} value={g.gym_id}>{g.name}</option>)}
                  </select>
                </label>
              )}
              <button type="button" className="button-secondary" aria-pressed={selected === NEW}
                onClick={() => { setSelected(NEW); setNotice(null); }}>Register a gym</button>
            </div>
          )}
          <p className={notice ? 'notice' : 'visually-hidden'} role="status">{notice}</p>
          {loadError && <p role="alert">Gym listings couldn’t load. Reload the page to try again.</p>}
          {!gyms && !loadError && <p role="status">Loading gym listings…</p>}
          {gyms && selected != null && (
            <>
              {gym && <p className="request-meta listing-summary">
                {gym.equipment.length} equipment {gym.equipment.length === 1 ? 'type' : 'types'} listed ·{' '}
                <a href={'#/gyms/' + gym.gym_id}>View on the map</a>
              </p>}
              <GymForm key={selected} gym={gym} center={center} onSaved={saved} />
            </>
          )}
        </section>
      </main>
    </>
  );
}
