import React, { useEffect, useMemo, useState } from 'react';
import { getGym, listGyms, usesDemoData } from './gyms.js';
import { listSponsoredAds } from './ads.js';
import { GymMap } from './GymMap.jsx';
import './discovery.css';

function GymDetails({ gymId, canReport }) {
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
      <h2>{gym.name}</h2>
      <p className="muted">{gym.address}</p>
      {gym.photo_url && <img className="gym-photo" src={gym.photo_url} alt={'Photo of ' + gym.name}
        loading="lazy" referrerPolicy="no-referrer" onError={(event) => { event.currentTarget.hidden = true; }} />}
      {!usesDemoData && <div className="og-actions">
        <a href={'#/gyms/' + gymId + '/reviews'}>Reviews</a>
        {canReport && <a href={'#/gyms/' + gymId + '/report'}>Report a problem</a>}
      </div>}
      <h3>Equipment</h3>
      {gym.equipment.length ? (
        <ul className="equipment">
          {gym.equipment.map((item) => (
            <li key={item.equipment_type_id}>
              <strong>{item.name} × {item.quantity}</strong>
              <span>{item.quantity === 0 ? 'Out of service' : item.condition_status || 'Condition unlisted'}</span>
            </li>
          ))}
        </ul>
      ) : <p>No equipment listed yet.</p>}
      <h3>Accessibility</h3>
      <p className="muted">{gym.accessibility_info || 'Accessibility details haven’t been added yet.'}</p>
    </>
  );
}

export function DiscoveryPage({ header, initialId = null, canReport }) {
  const [gyms, setGyms] = useState(null);
  const [error, setError] = useState(false);
  const [sponsoredAd, setSponsoredAd] = useState(null);
  const [adError, setAdError] = useState(false);
  const [query, setQuery] = useState('');
  const [selectedId, setSelectedId] = useState(initialId);

  useEffect(() => {
    const request = new AbortController();
    listGyms(request.signal).then((results) => {
      if (!request.signal.aborted) setGyms(results);
    }).catch(() => {
      if (!request.signal.aborted) setError(true);
    });
    return () => request.abort();
  }, []);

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
    const search = query.trim().toLowerCase();
    return (gyms ?? []).filter((gym) =>
      `${gym.name} ${gym.address ?? ''}`.toLowerCase().includes(search),
    );
  }, [gyms, query]);

  const activeId = visibleGyms.find((gym) => gym.gym_id === selectedId)?.gym_id
    ?? visibleGyms[0]?.gym_id;

  return (
    <>
      <a className="skip-link" href="#discovery">Skip to gym discovery</a>
      {header ?? <header className="site-header">
        <span className="wordmark" translate="no">Open<span>Gym</span></span>
        {usesDemoData && <span className="demo-label">Demo listings</span>}
      </header>}
      <main className="discovery" id="discovery" tabIndex={-1}>
        <div className="explorer">
          <div className="discovery-panel">
            <section className="intro" aria-labelledby="discovery-title">
              <h1 id="discovery-title">Find an outdoor gym</h1>
              <label htmlFor="gym-search">Gym or neighborhood</label>
              <input id="gym-search" name="gym-search" type="search" autoComplete="off"
                placeholder={usesDemoData ? "Try Harlem…" : "Try Long Island City…"} value={query}
                onChange={(event) => setQuery(event.target.value)} />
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
              <h2 id="locations-title">{gyms ? visibleGyms.length + (visibleGyms.length === 1 ? ' gym' : ' gyms') : 'Gyms'}</h2>
              {error && <p role="alert">Gyms couldn’t load. Refresh the page to try again.</p>}
              {!gyms && !error && <p role="status">Loading gyms…</p>}
              {gyms && !visibleGyms.length && <p role="status">No gyms match your search.</p>}
              <ul className="gym-list">
                {visibleGyms.map((gym) => (
                  <li key={gym.gym_id}>
                    <button type="button" aria-pressed={activeId === gym.gym_id}
                      onClick={() => setSelectedId(gym.gym_id)}>
                      <strong>{gym.name}</strong>
                      <span>{gym.address}</span>
                      <span className="gym-rating">
                        {gym.review_count > 0 && gym.average_rating != null
                          ? `Average rating ${Number(gym.average_rating).toFixed(1)} out of 5 · ${gym.review_count} ${gym.review_count === 1 ? 'review' : 'reviews'}`
                          : 'No reviews yet'}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
            {activeId != null && (
              <section className="details" aria-label="Selected gym details" aria-live="polite">
                <GymDetails canReport={canReport} key={activeId} gymId={activeId} />
              </section>
            )}
          </div>
          <GymMap gyms={visibleGyms} selectedId={activeId} onSelect={setSelectedId} />
        </div>
      </main>
    </>
  );
}
