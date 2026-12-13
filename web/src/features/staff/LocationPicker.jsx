import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import '../discovery/discovery.css';

const fallbackCenter = [40.79, -73.95];

export function point(latitude, longitude) {
  if (latitude === '' || longitude === '') return null;
  const lat = Number(latitude);
  const lng = Number(longitude);
  if (!Number.isFinite(lat) || !Number.isFinite(lng) || Math.abs(lat) > 90 || Math.abs(lng) > 180) return null;
  return [lat, lng];
}

// The database stores six decimal places (about 10 cm).
const round = (value) => Number(value.toFixed(6));

// Click the map, or drag the pin, to set a gym's location. The latitude and
// longitude fields beside it stay the keyboard-accessible way to do the same.
export function LocationPicker({ latitude, longitude, center, onPick, label }) {
  const element = useRef(null);
  const map = useRef(null);
  const marker = useRef(null);
  const pick = useRef(onPick);
  pick.current = onPick;

  useEffect(() => {
    const start = point(latitude, longitude);
    // On touch screens one finger scrolls the page instead of panning the map;
    // pinch to zoom, tap to place the pin, or drag the pin itself.
    const touch = window.matchMedia('(pointer: coarse)').matches;
    const instance = L.map(element.current, { scrollWheelZoom: false, dragging: !touch })
      .setView(start ?? center ?? fallbackCenter, start ? 16 : 12);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(instance);
    instance.on('click', (event) => pick.current(round(event.latlng.lat), round(event.latlng.lng)));
    map.current = instance;
    const observer = new ResizeObserver(() => instance.invalidateSize());
    observer.observe(element.current);
    return () => {
      observer.disconnect();
      instance.remove();
      map.current = null;
      marker.current = null;
    };
    // The view is set once; later changes move the pin below.
  }, []);

  useEffect(() => {
    const at = point(latitude, longitude);
    if (!at) {
      marker.current?.remove();
      marker.current = null;
      return;
    }
    if (marker.current) {
      marker.current.setLatLng(at);
    } else {
      const icon = L.divIcon({ className: 'gym-marker gym-marker-selected', iconSize: [22, 22] });
      marker.current = L.marker(at, { icon, draggable: true, title: 'Gym location', alt: 'Gym location' })
        .on('dragend', () => {
          const { lat, lng } = marker.current.getLatLng();
          pick.current(round(lat), round(lng));
        })
        .addTo(map.current);
    }
    if (!map.current.getBounds().contains(at)) {
      const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      map.current.panTo(at, { animate: !reduceMotion });
    }
  }, [latitude, longitude]);

  return <div className="location-picker" ref={element} role="region" aria-label={label} />;
}
