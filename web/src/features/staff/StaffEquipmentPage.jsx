import React, { useEffect, useRef, useState } from 'react';
import {
  addGymEquipment, createEquipmentType, listEquipmentTypes, listStaffGyms, removeGymEquipment,
  updateGymEquipment,
} from './staffApi.js';
import '../discovery/discovery.css';
import './staff.css';

const CONDITIONS = ['good', 'fair', 'poor'];
const NEW_TYPE = 'new';
const reports = (n) => `${n} ${n === 1 ? 'report' : 'reports'}`;
const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' });

function errorMessage(error) {
  if (error.status === 403) return 'Only municipal staff can change equipment.';
  if (error.status === 404) return 'That gym isn’t managed by your municipality.';
  // 409s explain themselves: a duplicate, a type name in use, or a removal blocked by reports.
  if (error.status === 409) return error.detail || 'That change conflicts with existing equipment.';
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

function InventoryRow({ gymId, item, onSaved, onRemoved }) {
  const [quantity, setQuantity] = useState(String(item.quantity));
  const [condition, setCondition] = useState(item.condition_status);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(null);
  const [confirming, setConfirming] = useState(false);
  const removeButton = useRef(null);
  const keep = () => {
    setConfirming(false);
    requestAnimationFrame(() => removeButton.current?.focus());
  };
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

  async function remove() {
    setPending(true);
    setError(null);
    try {
      await removeGymEquipment(gymId, item.equipment_type_id);
      onRemoved(item);
    } catch (failure) {
      setError(errorMessage(failure));
      setPending(false);
      setConfirming(false);
    }
  }

  return (
    <li className="request-card">
      <form className="inventory-row" onSubmit={save}>
        <div>
          <h3>{item.name}</h3>
          <p className="request-meta">
            {item.category} · Updated {dateFormat.format(new Date(item.updated_at))}
            {item.report_count > 0 && <> · {reports(item.report_count)}</>}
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
      {item.report_count === 0 && !confirming && (
        <button type="button" className="button-secondary inventory-remove" ref={removeButton}
          onClick={() => setConfirming(true)}>
          Remove from this gym
        </button>
      )}
      {confirming && (
        <div className="inventory-confirm" role="group" aria-label={`Remove ${item.name}`}>
          <p>Remove {item.name} from this gym? Residents will no longer see it. Use this for equipment
            listed by mistake; to retire equipment, set its quantity to 0.</p>
          <div>
            <button type="button" className="button-primary button-danger" disabled={pending} onClick={remove}
              autoFocus>{pending ? 'Removing…' : 'Remove'}</button>
            <button type="button" className="button-secondary" disabled={pending}
              onClick={keep}>Keep it</button>
          </div>
        </div>
      )}
      {error && <p className="request-error" role="alert">{error}</p>}
    </li>
  );
}

function AddEquipmentForm({ gym, types, onAdded }) {
  const available = types.filter(
    (t) => !gym.equipment.some((e) => e.equipment_type_id === t.equipment_type_id),
  );
  const categories = [...new Set(types.map((t) => t.category))].sort();
  const [typeId, setTypeId] = useState(available.length ? '' : NEW_TYPE);
  const [newName, setNewName] = useState('');
  const [newCategory, setNewCategory] = useState(categories[0] ?? '');
  const [quantity, setQuantity] = useState('1');
  const [condition, setCondition] = useState('good');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(null);
  const creating = typeId === NEW_TYPE;

  async function add(event) {
    event.preventDefault();
    if (!typeId) return setError('Choose an equipment type.');
    setPending(true);
    setError(null);
    try {
      // A new type is created first; if adding it to the gym then fails, the
      // type still exists and shows up in the list next time.
      const type = creating
        ? await createEquipmentType({ name: newName, category: newCategory })
        : { equipment_type_id: Number(typeId) };
      const created = await addGymEquipment(gym.gym_id, {
        equipment_type_id: type.equipment_type_id, quantity: Number(quantity), condition_status: condition,
      });
      onAdded(created);
    } catch (failure) {
      setError(failure.status === 422 && creating
        ? 'Enter a name (up to 60 characters) and a category (up to 40).'
        : errorMessage(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <form className="inventory-row add-equipment" onSubmit={add} aria-label={`Add equipment to ${gym.name}`}>
      <label htmlFor="add-type">
        Add equipment
        <select id="add-type" value={typeId} onChange={(e) => { setTypeId(e.target.value); setError(null); }}>
          {available.length > 0 && <option value="">Choose a type…</option>}
          {available.map((t) => (
            <option key={t.equipment_type_id} value={t.equipment_type_id}>{t.name}</option>
          ))}
          <option value={NEW_TYPE}>New equipment type…</option>
        </select>
      </label>
      {creating && <>
        <label htmlFor="add-new-name">
          Name
          <input id="add-new-name" required maxLength={60} value={newName} autoComplete="off"
            placeholder="e.g. Dip station" onChange={(e) => setNewName(e.target.value)} />
        </label>
        <label htmlFor="add-new-category">
          Category
          <input id="add-new-category" required maxLength={40} value={newCategory} list="add-categories"
            autoComplete="off" onChange={(e) => setNewCategory(e.target.value)} />
          <datalist id="add-categories">
            {categories.map((c) => <option key={c} value={c} />)}
          </datalist>
        </label>
      </>}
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
      {creating && <p className="request-meta add-new-hint">New types are shared with every municipality and
        can’t be renamed later. Check the list first.</p>}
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

  function removed(item) {
    setNotice(`${item.name} removed from ${gym.name}.`);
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
                    gymId={gym.gym_id} item={item} onSaved={(row) => saved(row, 'updated')}
                    onRemoved={removed} />
                ))}
              </ul>
              <AddEquipmentForm key={gym.gym_id + ':' + gym.equipment.length + ':' + types.length}
                gym={gym} types={types} onAdded={(row) => saved(row, 'added')} />
            </>
          )}
        </section>
      </main>
    </>
  );
}
