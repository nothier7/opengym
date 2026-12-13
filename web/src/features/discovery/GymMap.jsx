import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { waypoint } from './waypoint.js';

const cityCenter = [40.79, -73.95];

function coordinatesFor(gym) {
  if (gym.latitude == null || gym.longitude == null ||
      gym.latitude === '' || gym.longitude === '') return null;
  const latitude = Number(gym.latitude);
  const longitude = Number(gym.longitude);
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude) ||
      Math.abs(latitude) > 90 || Math.abs(longitude) > 180) return null;
  return [latitude, longitude];
}

export function GymMap({ gyms, selectedId, onSelect, origin = null }) {
  const element = useRef(null);
  const map = useRef(null);
  const markers = useRef(new Map());
  const selected = useRef(selectedId);
  selected.current = selectedId;

  useEffect(() => {
    const instance = L.map(element.current, { scrollWheelZoom: false }).setView(cityCenter, 12);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(instance);
    map.current = instance;
    // Phones hide the map until it's opened, so re-measure and bring the
    // selected gym into view whenever its size changes.
    const observer = new ResizeObserver(() => {
      instance.invalidateSize();
      const marker = markers.current.get(selected.current);
      if (marker && instance.getSize().x > 0 && !instance.getBounds().contains(marker.getLatLng())) {
        instance.panTo(marker.getLatLng(), { animate: false });
      }
    });
    observer.observe(element.current);
    return () => {
      observer.disconnect();
      instance.remove();
      map.current = null;
    };
  }, []);

  useEffect(() => {
    const group = L.layerGroup().addTo(map.current);
    // On touch screens a tap would open the hover label, which repeats the
    // selected-gym card and runs off narrow screens; each pin keeps its aria-label.
    const touch = window.matchMedia('(pointer: coarse)').matches;
    const activeMarkers = new Map();

    gyms.forEach((gym, index) => {
      const coordinates = coordinatesFor(gym);
      if (!coordinates) return;
      const hasRating = gym.review_count > 0 && gym.average_rating != null;
      const markerLabel = document.createElement('span');
      markerLabel.textContent = waypoint(index);
      const icon = L.divIcon({ className: 'gym-marker', html: markerLabel, iconSize: [34, 34] });
      const label = document.createElement('span');
      const rating = hasRating
        ? `Average rating ${Number(gym.average_rating).toFixed(1)} out of 5 from ${gym.review_count} ${gym.review_count === 1 ? 'review' : 'reviews'}`
        : 'No reviews yet';
      label.textContent = `${waypoint(index)} · ${gym.name} · ${rating}`;
      const marker = L.marker(coordinates, { icon, title: gym.name, alt: gym.name })
        .on('click', () => onSelect(gym.gym_id))
        .addTo(group);
      if (!touch) marker.bindTooltip(label);
      marker.getElement()?.setAttribute('aria-label', `${gym.name} · ${rating}`);
      activeMarkers.set(gym.gym_id, marker);
    });

    markers.current = activeMarkers;
    return () => {
      group.remove();
    };
  }, [gyms, onSelect]);

  useEffect(() => {
    for (const [id, marker] of markers.current) {
      marker.getElement()?.classList.toggle('gym-marker-selected', id === selectedId);
    }
    const marker = markers.current.get(selectedId);
    if (marker && !map.current.getBounds().contains(marker.getLatLng())) {
      const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      map.current.panTo(marker.getLatLng(), { animate: !reduceMotion });
    }
  }, [gyms, selectedId]);

  // "You are here" dot while gyms are sorted by distance.
  useEffect(() => {
    if (!origin) return undefined;
    const dot = L.circleMarker([origin.lat, origin.lng], {
      radius: 8, color: '#ffffff', weight: 3, fillColor: '#2a5d78', fillOpacity: 1,
    }).bindTooltip('You are here').addTo(map.current);
    return () => dot.remove();
  }, [origin]);

  return <div className="gym-map" ref={element} role="region" aria-label="Map of outdoor gyms" />;
}
