import React, { useEffect, useMemo, useRef, useState } from 'react';
import { getGym, listEquipmentTypes, listGyms, usesDemoData } from './gyms.js';
import { listSponsoredAds } from './ads.js';
import { GymMap } from './GymMap.jsx';
import './discovery.css';
import { hideOnError } from '../../photos.jsx';
import { waypoint } from './waypoint.js';
import RecentReviews from '../resident/RecentReviews.jsx';

const CONDITIONS = ['good', 'fair', 'poor'];

function searchText(value) {
  return value.toLowerCase().replace(/['‘’]/g, '').trim().replace(/\s+/g, ' ');
}

function conditionKey(item) {
  if (item.quantity === 0) return 'out';
  const status = (item.condition_status || '').trim().toLowerCase();
  return CONDITIONS.includes(status) ? status : undefined;
}

const hasRating = (gym) => gym.review_count > 0 && gym.average_rating != null;
const reviewCount = (gym) => `${gym.review_count} ${gym.review_count === 1 ? 'review' : 'reviews'}`;
// Compact on screen, spelled out for screen readers.
const shortRating = (gym) => (hasRating(gym)
  ? `★ ${Number(gym.average_rating).toFixed(1)} · ${reviewCount(gym)}` : 'No reviews yet');
const fullRating = (gym) => (hasRating(gym)
  ? `Average rating ${Number(gym.average_rating).toFixed(1)} out of 5 · ${reviewCount(gym)}` : 'No reviews yet');

function GymDetails({ gymId, canReport, label, summary }) {
  const [gym, setGym] = useState(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    const request = new AbortController();
    getGym(gymId, request.signal).then((loadedGym) => {
      if (!request.signal.aborted) setGym(loadedGym);
    }).catch(() => {
      if (!request.signal.aborted) setError(true);
    });
    return () => request.abort();
  }, [gymId]);

  if (error) return <p role="alert">Gym details couldn’t load. Refresh the page to try again.</p>;
  if (!gym) return <p role="status">Loading gym details…</p>;

  return (
    <>
      <p className="details-band">
        <span>Waypoint {label}</span>
        {summary && <><span aria-hidden="true">{shortRating(summary)}</span>
          <span className="visually-hidden">{fullRating(summary)}</span></>}
      </p>
      <h2>{gym.name}</h2>
      <p className="muted">{gym.address}</p>
      {gym.photo_url && <img className="gym-photo" src={gym.photo_url} alt={'Photo of ' + gym.name}
        loading="lazy" referrerPolicy="no-referrer" onError={hideOnError} />}
      {!usesDemoData && <div className="og-actions">
        <a href={'#/gyms/' + gymId + '/reviews'}>Reviews</a>
        {canReport && <a href={'#/gyms/' + gymId + '/report'}>Report a problem</a>}
      </div>}
      <h3>Equipment</h3>
      {gym.equipment.length ? (
        <ul className="equipment">
          {gym.equipment.map((item) => (
            <li key={item.equipment_type_id} data-condition={conditionKey(item)}>
              <span className="qty">{item.quantity}</span>
              <strong>{item.name}</strong>
              <span className="condition">{item.quantity === 0 ? 'Out of service' : item.condition_status || 'Condition unlisted'}</span>
            </li>
          ))}
        </ul>
      ) : <p>No equipment listed yet.</p>}
      <h3>Accessibility</h3>
      <p className="muted">{gym.accessibility_info || 'Accessibility details haven’t been added yet.'}</p>
      <RecentReviews gymId={gymId} href={usesDemoData ? null : '#/gyms/' + gymId + '/reviews'} />
    </>
  );
}

// The API returns kilometres; the UI shows miles for US visitors.
const miles = (km) => `${(km * 0.621371).toFixed(1)} mi away`;

// Filter value: '' (any), 'type:<id>' or 'category:<name>'.
function parseFilter(value) {
  if (value.startsWith('type:')) return { equipmentTypeId: Number(value.slice(5)) };
  if (value.startsWith('category:')) return { category: value.slice(9) };
  return {};
}

function EquipmentFilter({ types, value, onChange }) {
  const categories = [...new Set(types.map((type) => type.category))];
  const label = (category) => category.charAt(0).toUpperCase() + category.slice(1);
  return (
    <div className="filter-field">
      <label htmlFor="equipment-filter">Equipment</label>
      <select id="equipment-filter" value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">Any equipment</option>
        {categories.map((category) => (
          <optgroup key={category} label={label(category)}>
            <option value={'category:' + category}>Any {category} equipment</option>
            {types.filter((type) => type.category === category).map((type) => (
              <option key={type.equipment_type_id} value={'type:' + type.equipment_type_id}>
                {type.name}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </div>
  );
}

export function DiscoveryPage({ header, initialId = null, canReport }) {
  const [gyms, setGyms] = useState(null);
  const [error, setError] = useState(false);
  const [sponsoredAd, setSponsoredAd] = useState(null);
  const [adError, setAdError] = useState(false);
  const [query, setQuery] = useState('');
  const [selectedId, setSelectedId] = useState(initialId);
  const [types, setTypes] = useState([]);
  const [equipment, setEquipment] = useState('');
  const [near, setNear] = useState(null);
  const [locating, setLocating] = useState(false);
  const [locationError, setLocationError] = useState('');
  // Phones show the list or the map, not both; wider screens show both side by side.
  const [view, setView] = useState('list');
  const [detailsRequest, setDetailsRequest] = useState(0);
  const details = useRef(null);

  useEffect(() => {
    if (!detailsRequest || !details.current) return;
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    details.current.scrollIntoView({ block: 'start', behavior: reduceMotion ? 'auto' : 'smooth' });
    details.current.focus({ preventScroll: true });
  }, [detailsRequest]);

  function showDetails() {
    setView('list');
    setDetailsRequest((count) => count + 1);
  }

  useEffect(() => {
    const request = new AbortController();
    listEquipmentTypes(request.signal).then((results) => {
      if (!request.signal.aborted) setTypes(results);
    }).catch(() => {});  // Without types the filter is simply hidden.
    return () => request.abort();
  }, []);

  useEffect(() => {
    const request = new AbortController();
    setError(false);
    listGyms({ ...parseFilter(equipment), near }, request.signal).then((results) => {
      if (!request.signal.aborted) setGyms(results);
    }).catch(() => {
      if (!request.signal.aborted) setError(true);
    });
    return () => request.abort();
  }, [equipment, near]);

  function changeEquipment(value) {
    setEquipment(value);
    setSelectedId(null);
  }

  function toggleNearMe() {
    setLocationError('');
    if (near) {
      setNear(null);
      return;
    }
    if (!navigator.geolocation) {
      setLocationError('This browser can’t share your location. Search by neighborhood instead.');
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLocating(false);
        setSelectedId(null);  // Select the nearest gym.
        setNear({ lat: coords.latitude, lng: coords.longitude });
      },
      (failure) => {
        setLocating(false);
        setLocationError(failure.code === failure.PERMISSION_DENIED
          ? 'Location access is off. Allow it in your browser, or search by neighborhood.'
          : 'Your location couldn’t be found. Try again, or search by neighborhood.');
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 },
    );
  }

  useEffect(() => {
    const request = new AbortController();
    listSponsoredAds(request.signal).then((ads) => {
      if (!request.signal.aborted) setSponsoredAd(ads[0] ?? null);
    }).catch(() => {
      if (!request.signal.aborted) setAdError(true);
    });
    return () => request.abort();
  }, []);

  const visibleGyms = useMemo(() => {
    const search = searchText(query);
    return (gyms ?? []).filter((gym) =>
      searchText(`${gym.name} ${gym.address ?? ''}`).includes(search),
    );
  }, [gyms, query]);

  const activeId = visibleGyms.find((gym) => gym.gym_id === selectedId)?.gym_id
    ?? visibleGyms[0]?.gym_id;
  const activeIndex = visibleGyms.findIndex((gym) => gym.gym_id === activeId);

  return (
    <>
      <a className="skip-link" href="#discovery">Skip to gym discovery</a>
      {header ?? <header className="site-header">
        <span className="wordmark" translate="no">Open<span>Gym</span></span>
        {usesDemoData && <span className="demo-label">Demo listings</span>}
      </header>}
      <main className="discovery" id="discovery" tabIndex={-1}>
        <div className="view-toggle" role="group" aria-label="Show gyms as">
          <button type="button" aria-pressed={view === 'list'} onClick={() => setView('list')}>List</button>
          <button type="button" aria-pressed={view === 'map'} onClick={() => setView('map')}>Map</button>
        </div>
        <div className="explorer" data-view={view}>
          <div className="discovery-panel">
            <section className="intro" aria-labelledby="discovery-title">
              <p className="eyebrow">Field log · Free outdoor gyms</p>
              <h1 id="discovery-title">Find an <em>outdoor gym</em></h1>
              <label htmlFor="gym-search">Gym or neighborhood</label>
              <input id="gym-search" name="gym-search" type="search" autoComplete="off"
                placeholder={usesDemoData ? "Try Harlem…" : "Try Long Island City…"} value={query}
                onChange={(event) => setQuery(event.target.value)} />
              <div className="filters">
                {types.length > 0 && <EquipmentFilter types={types} value={equipment} onChange={changeEquipment} />}
                <button type="button" className="near-button" aria-pressed={Boolean(near)}
                  onClick={toggleNearMe} disabled={locating}>
                  {locating ? 'Finding you…' : near ? 'Nearest first · Clear' : 'Near me'}
                </button>
              </div>
              {locationError && <p className="filter-note" role="alert">{locationError}</p>}
            </section>
            {adError && <p className="sponsored-error" role="status">Sponsored information is temporarily unavailable.</p>}
            {sponsoredAd && (
              <aside className="sponsored-card" aria-label="Sponsored">
                <p className="sponsored-label">Sponsored</p>
                <img src={sponsoredAd.image_url} alt={`${sponsoredAd.partner_name} sponsored ad`} loading="lazy" />
                <p className="sponsored-name">{sponsoredAd.partner_name}</p>
              </aside>
            )}
            <section className="locations" aria-labelledby="locations-title">
              <h2 id="locations-title">
                {gyms ? visibleGyms.length + (visibleGyms.length === 1 ? ' gym' : ' gyms') : 'Gyms'}
                {gyms && near ? ' · nearest first' : ''}
              </h2>
              {error && <p role="alert">Gyms couldn’t load. Refresh the page to try again.</p>}
              {!gyms && !error && <p role="status">Loading gyms…</p>}
              {gyms && !visibleGyms.length && <p role="status">
                {equipment && !query.trim()
                  ? 'No gyms have that equipment in service right now.'
                  : 'No gyms match your search.'}
              </p>}
              <ul className="gym-list">
                {visibleGyms.map((gym, index) => (
                  <li key={gym.gym_id}>
                    <button type="button" aria-pressed={activeId === gym.gym_id}
                      onClick={() => setSelectedId(gym.gym_id)}>
                      <span className="waypoint" aria-hidden="true">{waypoint(index)}</span>
                      <strong>{gym.name}</strong>
                      <span>{gym.address}</span>
                      <span className="gym-rating">
                        <span aria-hidden="true">{shortRating(gym)}</span>
                        <span className="visually-hidden">{fullRating(gym)}</span>
                      </span>
                      {gym.distance_km != null && <span className="distance">{miles(gym.distance_km)}</span>}
                    </button>
                  </li>
                ))}
              </ul>
            </section>
            {activeId != null && (
              <section className="details" aria-label="Selected gym details" aria-live="polite"
                ref={details} tabIndex={-1}>
                <GymDetails canReport={canReport} key={activeId} gymId={activeId}
                  label={waypoint(activeIndex)} summary={visibleGyms[activeIndex]} />
              </section>
            )}
          </div>
          <div className="map-area">
            <GymMap gyms={visibleGyms} selectedId={activeId} onSelect={setSelectedId} origin={near} />
            {activeIndex >= 0 && (
              <div className="map-card" aria-live="polite">
                <span className="waypoint" aria-hidden="true">{waypoint(activeIndex)}</span>
                <p>
                  <strong>{visibleGyms[activeIndex].name}</strong>
                  <span aria-hidden="true">{shortRating(visibleGyms[activeIndex])}</span>
                  <span className="visually-hidden">{fullRating(visibleGyms[activeIndex])}</span>
                </p>
                <button type="button" onClick={showDetails}>Details</button>
              </div>
            )}
          </div>
        </div>
      </main>
    </>
  );
}
