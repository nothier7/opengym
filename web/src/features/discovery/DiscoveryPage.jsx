import React, { useEffect, useMemo, useState } from 'react';
import { getGym, listGyms, usesDemoData } from './gyms.js';
import { GymMap } from './GymMap.jsx';
import './discovery.css';

function GymDetails({ gymId }) {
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

  if (error) return <p role="alert">Gym details couldn’t load. Select a gym to try again.</p>;
  if (!gym) return <p role="status">Loading gym details…</p>;

  return (
    <>
      <h2>{gym.name}</h2>
      <p className="muted">{gym.address}</p>
      <h3>Equipment</h3>
      {gym.equipment.length ? (
        <ul className="equipment">
          {gym.equipment.map((item) => (
            <li key={item.equipment_type_id}>
              <strong>{item.name} × {item.quantity}</strong>
              <span>{item.condition_status || 'Condition unlisted'}</span>
            </li>
          ))}
        </ul>
      ) : <p>No equipment listed yet.</p>}
      <h3>Accessibility</h3>
      <p className="muted">{gym.accessibility_info || 'Accessibility details haven’t been added yet.'}</p>
    </>
  );
}

export function DiscoveryPage() {
  const [gyms, setGyms] = useState(null);
  const [error, setError] = useState(false);
  const [query, setQuery] = useState('');
  const [selectedId, setSelectedId] = useState(null);

  useEffect(() => {
    const request = new AbortController();
    listGyms(request.signal).then((results) => {
      if (!request.signal.aborted) setGyms(results);
    }).catch(() => {
      if (!request.signal.aborted) setError(true);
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
    <main className="discovery">
      <header className="site-header">
        <span className="wordmark">Open<span>Gym</span></span>
        {usesDemoData && <span className="demo-label">Demo listings</span>}
      </header>
      <section className="intro" aria-labelledby="discovery-title">
        <h1 id="discovery-title">Find an outdoor gym</h1>
        <label htmlFor="gym-search">Search by gym name or neighborhood</label>
        <input id="gym-search" type="search" value={query}
          onChange={(event) => setQuery(event.target.value)} />
      </section>
      <div className="explorer">
        <section className="locations" aria-labelledby="locations-title">
          <h2 id="locations-title">Gyms</h2>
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
                </button>
              </li>
            ))}
          </ul>
        </section>
        <GymMap gyms={visibleGyms} selectedId={activeId} onSelect={setSelectedId} />
        {activeId != null && (
          <section className="details" aria-label="Selected gym details">
            <GymDetails key={activeId} gymId={activeId} />
          </section>
        )}
      </div>
    </main>
  );
}
