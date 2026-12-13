import React, { useEffect, useState } from 'react';
import {
  addGymEquipment, listEquipmentTypes, listStaffGyms, updateGymEquipment,
} from './staffApi.js';
import '../discovery/discovery.css';
import './staff.css';

const CONDITIONS = ['good', 'fair', 'poor'];
const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' });

function errorMessage(error) {
  if (error.status === 403) return 'Only municipal staff can change equipment.';
  if (error.status === 404) return 'That gym isn’t managed by your municipality.';
  if (error.status === 409) return 'This gym already lists that equipment. Change its quantity instead.';
  if (error.status === 422) return 'Check the quantity and condition.';
  return 'The change couldn’t be saved. Try again.';
}

function ConditionSelect({ value, onChange, id }) {
  return (
    <select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
      {CONDITIONS.map((c) => <option key={c} value={c}>{c}</option>)}
    </select>
  );
}

function InventoryRow({ gymId, item, onSaved }) {
  const [quantity, setQuantity] = useState(String(item.quantity));
  const [condition, setCondition] = useState(item.condition_status);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(null);
  const changed = Number(quantity) !== item.quantity || condition !== item.condition_status;
  const outOfService = item.quantity === 0;
  const fieldId = `eq-${gymId}-${item.equipment_type_id}`;

  async function save(event) {
    event.preventDefault();
    const changes = {};
    if (Number(quantity) !== item.quantity) changes.quantity = Number(quantity);
    if (condition !== item.condition_status) changes.condition_status = condition;
    setPending(true);
    setError(null);
    try {
      onSaved(await updateGymEquipment(gymId, item.equipment_type_id, changes));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <li className="request-card">
      <form className="inventory-row" onSubmit={save}>
        <div>
          <h3>{item.name}</h3>
          <p className="request-meta">
            {item.category} · Updated {dateFormat.format(new Date(item.updated_at))}
          </p>
        </div>
        {outOfService && <span className="status-badge status-open">Out of service</span>}
        <label htmlFor={`${fieldId}-qty`}>
          Quantity
          <input id={`${fieldId}-qty`} type="number" min="0" max="999" required
            value={quantity} onChange={(e) => setQuantity(e.target.value)} />
        </label>
        <label htmlFor={`${fieldId}-cond`}>
          Condition
          <ConditionSelect id={`${fieldId}-cond`} value={condition} onChange={setCondition} />
        </label>
        <button type="submit" className="button-primary" disabled={!changed || pending}>
          {pending ? 'Saving…' : 'Save'}
        </button>
      </form>
      {Number(quantity) === 0 && !outOfService && (
        <p className="request-meta">Quantity 0 takes it out of service: residents can’t report it,
          and past reports stay.</p>
      )}
      {error && <p className="request-error" role="alert">{error}</p>}
    </li>
  );
}

function AddEquipmentForm({ gym, types, onAdded }) {
  const available = types.filter(
    (t) => !gym.equipment.some((e) => e.equipment_type_id === t.equipment_type_id),
  );
  const [typeId, setTypeId] = useState('');
  const [quantity, setQuantity] = useState('1');
  const [condition, setCondition] = useState('good');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(null);

  if (!available.length) {
    return <p className="request-meta add-equipment">Every equipment type is already listed here.</p>;
  }

  async function add(event) {
    event.preventDefault();
    if (!typeId) return setError('Choose an equipment type.');
    setPending(true);
    setError(null);
    try {
      const created = await addGymEquipment(gym.gym_id, {
        equipment_type_id: Number(typeId), quantity: Number(quantity), condition_status: condition,
      });
      setTypeId('');
      setQuantity('1');
      onAdded(created);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <form className="inventory-row add-equipment" onSubmit={add} aria-label={`Add equipment to ${gym.name}`}>
      <label htmlFor="add-type">
        Add equipment
        <select id="add-type" value={typeId} onChange={(e) => setTypeId(e.target.value)}>
          <option value="">Choose a type…</option>
          {available.map((t) => (
            <option key={t.equipment_type_id} value={t.equipment_type_id}>{t.name}</option>
          ))}
        </select>
      </label>
      <label htmlFor="add-qty">
        Quantity
        <input id="add-qty" type="number" min="1" max="999" required
          value={quantity} onChange={(e) => setQuantity(e.target.value)} />
      </label>
      <label htmlFor="add-cond">
        Condition
        <ConditionSelect id="add-cond" value={condition} onChange={setCondition} />
      </label>
      <button type="submit" className="button-primary" disabled={pending}>
        {pending ? 'Adding…' : 'Add'}
      </button>
      {error && <p className="request-error" role="alert">{error}</p>}
    </form>
  );
}

export function StaffEquipmentPage({ header }) {
  const [gyms, setGyms] = useState(null);
  const [types, setTypes] = useState([]);
  const [gymId, setGymId] = useState(null);
  const [loadError, setLoadError] = useState(false);
  const [notice, setNotice] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(false);
    Promise.all([listStaffGyms(controller.signal), listEquipmentTypes(controller.signal)])
      .then(([gymRows, typeRows]) => {
        if (controller.signal.aborted) return;
        setGyms(gymRows);
        setTypes(typeRows);
        setGymId((current) => current ?? gymRows[0]?.gym_id ?? null);
      })
      .catch(() => { if (!controller.signal.aborted) setLoadError(true); });
    return () => controller.abort();
  }, [reloadKey]);

  const gym = gyms?.find((g) => g.gym_id === gymId);

  function saved(item, verb) {
    setNotice(`${item.name} ${verb}: ${item.quantity} · ${item.condition_status}.`);
    setReloadKey((key) => key + 1);
  }

  return (
    <>
      {header}
      <main className="staff" id="staff-equipment" tabIndex={-1}>
        <section className="staff-panel" aria-labelledby="equipment-title">
          <div className="staff-intro">
            <h1 id="equipment-title">Equipment</h1>
            <p className="muted">Inventory at your municipality’s gyms. Residents report problems
              against this list.</p>
          </div>
          {gyms && gyms.length > 1 && (
            <div className="staff-toolbar">
              <div className="view-switch" role="group" aria-label="Choose gym">
                {gyms.map((g) => (
                  <button key={g.gym_id} type="button" aria-pressed={g.gym_id === gymId}
                    onClick={() => setGymId(g.gym_id)}>{g.name}</button>
                ))}
              </div>
            </div>
          )}
          <p className={notice ? 'notice' : 'visually-hidden'} role="status">{notice}</p>
          {loadError && <p role="alert">Equipment couldn’t load. Reload the page to try again.</p>}
          {!gyms && !loadError && <p role="status">Loading equipment…</p>}
          {gyms && !gyms.length && <p className="empty">Your municipality has no gyms listed.</p>}
          {gym && (
            <>
              <div className="staff-toolbar">
                <div>
                  <h2 className="gym-title">{gym.name}</h2>
                  <p className="request-meta">{gym.address}</p>
                </div>
              </div>
              <ul className="request-list">
                {gym.equipment.map((item) => (
                  <InventoryRow key={`${item.equipment_type_id}-${item.updated_at}`}
                    gymId={gym.gym_id} item={item} onSaved={(row) => saved(row, 'updated')} />
                ))}
              </ul>
              <AddEquipmentForm key={gym.gym_id + ':' + gym.equipment.length}
                gym={gym} types={types} onAdded={(row) => saved(row, 'added')} />
            </>
          )}
        </section>
      </main>
    </>
  );
}
