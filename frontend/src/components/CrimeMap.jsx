import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet.heat';
import useCrimeStore from '../store';

const LA_CENTER = [34.05, -118.35];

const MAP_TILES = {
  dark: {
    url: 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
    attr: '&copy; CartoDB'
  },
  light: {
    url: 'https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png',
    attr: '&copy; CartoDB Voyager'
  },
  satellite: {
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    attr: '&copy; Esri World Imagery'
  }
};

const SEVERITY_COLORS = {
  violent: '#f43f5e',
  property: '#f59e0b',
  other: '#3b82f6'
};

// Severity code → color for allCrimes layer (0=violent, 1=property, 2=other)
const SEVERITY_CODE_COLORS = ['#f43f5e', '#f59e0b', '#3b82f6'];


export default function CrimeMap() {
  const {
    crimes, heatmapData, hotspots, riskGrid,
    layers, timeSlices, timeIndex, mapStyle,
    policeStations
  } = useCrimeStore();

  const mapRef = useRef(null);
  const mapInstance = useRef(null);
  const tileLayerRef = useRef(null);
  const layersRef = useRef({
    points: null,
    heatmap: null,
    clusters: null,
    risk: null,
    timeTravel: null,
    police: null
  });

  // ─── Initialize Map ────────────────────────────────
  useEffect(() => {
    if (mapInstance.current) return;

    const map = L.map(mapRef.current, {
      center: LA_CENTER,
      zoom: 10,
      zoomControl: true,
      preferCanvas: true,
      maxZoom: 18,
      minZoom: 8
    });

    const tile = MAP_TILES[mapStyle] || MAP_TILES.dark;
    tileLayerRef.current = L.tileLayer(tile.url, { attribution: tile.attr, maxZoom: 19 }).addTo(map);
    mapInstance.current = map;

    return () => {
      if (mapInstance.current) {
        mapInstance.current.remove();
        mapInstance.current = null;
      }
    };
  }, []);

  // ─── Map Style Switching ──────────────────────────
  useEffect(() => {
    const map = mapInstance.current;
    if (!map) return;

    if (tileLayerRef.current) {
      map.removeLayer(tileLayerRef.current);
    }

    const tile = MAP_TILES[mapStyle] || MAP_TILES.dark;
    tileLayerRef.current = L.tileLayer(tile.url, { attribution: tile.attr, maxZoom: 19 }).addTo(map);
  }, [mapStyle]);

  // ─── Crime Points Layer (sample) ───────────────────
  useEffect(() => {
    const map = mapInstance.current;
    if (!map) return;

    if (layersRef.current.points) {
      map.removeLayer(layersRef.current.points);
      layersRef.current.points = null;
    }

    if (!layers.points || !crimes?.data?.features || layers.timeTravel) return;

    const markers = [];
    const features = crimes.data.features.slice(0, 20000);

    features.forEach(f => {
      const [lon, lat] = f.geometry.coordinates;
      const p = f.properties;
      const color = SEVERITY_COLORS[p.severity] || '#3b82f6';

      const marker = L.circleMarker([lat, lon], {
        radius: 3,
        fillColor: color,
        fillOpacity: 0.7,
        color: color,
        weight: 0.5,
        opacity: 0.9
      });

      marker.bindPopup(`
        <div class="popup-title">${p.crime_type}</div>
        <div class="popup-row"><span class="popup-label">Date</span><span class="popup-value">${p.date}</span></div>
        <div class="popup-row"><span class="popup-label">Time</span><span class="popup-value">${p.hour}:00</span></div>
        <div class="popup-row"><span class="popup-label">Area</span><span class="popup-value">${p.area}</span></div>
        <div class="popup-row"><span class="popup-label">Severity</span><span class="popup-value">${p.severity}</span></div>
        <div class="popup-row"><span class="popup-label">Premise</span><span class="popup-value">${p.premise}</span></div>
        <div class="popup-row"><span class="popup-label">Weapon</span><span class="popup-value">${p.weapon}</span></div>
        <div class="popup-row"><span class="popup-label">Victim</span><span class="popup-value">${p.victim_sex}, Age ${p.victim_age}</span></div>
      `, { maxWidth: 260 });

      markers.push(marker);
    });

    const group = L.layerGroup(markers);
    group.addTo(map);
    layersRef.current.points = group;
  }, [crimes, layers.points, layers.timeTravel, layers.allCrimes]);

  // ─── Heatmap Layer ─────────────────────────────────
  useEffect(() => {
    const map = mapInstance.current;
    if (!map) return;

    if (layersRef.current.heatmap) {
      map.removeLayer(layersRef.current.heatmap);
      layersRef.current.heatmap = null;
    }

    if (!layers.heatmap || !heatmapData.length || layers.timeTravel) return;

    const heat = L.heatLayer(heatmapData, {
      radius: 18,
      blur: 22,
      maxZoom: 14,
      max: 1.0,
      gradient: {
        0.1: '#1a1a6e',
        0.25: '#3b82f6',
        0.4: '#06b6d4',
        0.55: '#10b981',
        0.7: '#f59e0b',
        0.85: '#f97316',
        1.0: '#f43f5e'
      }
    });

    heat.addTo(map);
    layersRef.current.heatmap = heat;
  }, [heatmapData, layers.heatmap, layers.timeTravel]);

  // ─── Cluster Polygons Layer ────────────────────────
  useEffect(() => {
    const map = mapInstance.current;
    if (!map) return;

    if (layersRef.current.clusters) {
      map.removeLayer(layersRef.current.clusters);
      layersRef.current.clusters = null;
    }

    if (!layers.clusters || !hotspots?.clusters?.length) return;

    const clusterLayers = [];

    hotspots.clusters.forEach(cluster => {
      if (cluster.polygon && cluster.polygon.length >= 3) {
        const latlngs = cluster.polygon.map(p => [p[0], p[1]]);
        const riskColor = cluster.risk_score > 70 ? '#f43f5e'
          : cluster.risk_score > 40 ? '#f59e0b' : '#3b82f6';

        const polygon = L.polygon(latlngs, {
          color: riskColor,
          weight: 2,
          opacity: 0.8,
          fillColor: riskColor,
          fillOpacity: 0.15,
          dashArray: '4 4'
        });

        const topCrimes = Object.entries(cluster.top_crimes || {})
          .slice(0, 3)
          .map(([k, v]) => `<div class="popup-row"><span class="popup-label">${k}</span><span class="popup-value">${v}</span></div>`)
          .join('');

        polygon.bindPopup(`
          <div class="popup-title">Hotspot #${cluster.id + 1}</div>
          <div class="popup-row"><span class="popup-label">Incidents</span><span class="popup-value">${cluster.count.toLocaleString()}</span></div>
          <div class="popup-row"><span class="popup-label">Raw Risk</span><span class="popup-value">${cluster.raw_risk_score ?? cluster.risk_score}/100</span></div>
          <div class="popup-row"><span class="popup-label">Adjusted Risk</span><span class="popup-value" style="color:${riskColor};font-weight:700">${cluster.adjusted_risk_score ?? cluster.risk_score}/100</span></div>
          <div class="popup-row"><span class="popup-label">Distance Factor</span><span class="popup-value">×${cluster.distance_factor ?? '—'}</span></div>
          <div class="popup-row"><span class="popup-label">Nearest Station</span><span class="popup-value">${cluster.police_distance_km ?? '—'} km</span></div>
          <div class="popup-row"><span class="popup-label">Priority</span><span class="popup-value" style="color:#f59e0b;font-weight:700">${cluster.priority_score ?? '—'}</span></div>
          <div class="popup-row"><span class="popup-label">Violent</span><span class="popup-value">${cluster.severity?.violent || 0}</span></div>
          <div style="margin-top:6px;font-size:11px;color:var(--text-secondary);font-weight:600">Top Crimes:</div>
          ${topCrimes}
        `, { maxWidth: 300 });

        clusterLayers.push(polygon);

        // Center label — shows adjusted risk
        const adjustedRisk = cluster.adjusted_risk_score ?? cluster.risk_score;
        const center = L.latLng(cluster.center[0], cluster.center[1]);
        const label = L.marker(center, {
          icon: L.divIcon({
            className: 'cluster-label',
            html: `<div class="modern-label" style="--bg: ${riskColor}">
              <svg viewBox="0 0 24 24" width="10" height="10" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/></svg>
              <span>${cluster.count} · <small>ADJ.RISK</small> ${adjustedRisk}</span>
            </div>`,
            iconSize: [140, 24],
            iconAnchor: [70, 12]
          })
        });
        clusterLayers.push(label);
      }
    });

    const group = L.layerGroup(clusterLayers);
    group.addTo(map);
    layersRef.current.clusters = group;
  }, [hotspots, layers.clusters, layers.timeTravel]);

  // ─── Risk Grid Layer ───────────────────────────────
  useEffect(() => {
    const map = mapInstance.current;
    if (!map) return;

    if (layersRef.current.risk) {
      map.removeLayer(layersRef.current.risk);
      layersRef.current.risk = null;
    }

    if (!layers.risk || !riskGrid.length) return;

    const riskLayers = [];

    riskGrid.forEach(cell => {
      if (cell.risk_score < 5) return;

      const color = cell.risk_score > 70 ? '#f43f5e'
        : cell.risk_score > 40 ? '#f97316'
          : cell.risk_score > 20 ? '#f59e0b' : '#3b82f6';

      const opacity = Math.min(cell.risk_score / 120, 0.5);

      const rect = L.rectangle(cell.bounds, {
        color: color,
        weight: 0.5,
        opacity: 0.4,
        fillColor: color,
        fillOpacity: opacity
      });

      rect.bindPopup(`
        <div class="popup-title">Risk Zone</div>
        <div class="popup-row"><span class="popup-label">Risk Score</span><span class="popup-value" style="color:${color}">${cell.risk_score}/100</span></div>
        <div class="popup-row"><span class="popup-label">Crime Count</span><span class="popup-value">${cell.count.toLocaleString()}</span></div>
        <div class="popup-row"><span class="popup-label">Violent</span><span class="popup-value">${cell.violent}</span></div>
      `);

      riskLayers.push(rect);
    });

    const group = L.layerGroup(riskLayers);
    group.addTo(map);
    layersRef.current.risk = group;
  }, [riskGrid, layers.risk, layers.timeTravel]);

  // ─── Time Travel Layer ─────────────────────────────
  useEffect(() => {
    const map = mapInstance.current;
    if (!map || !timeSlices.length) return;

    if (layersRef.current.timeTravel) {
      map.removeLayer(layersRef.current.timeTravel);
      layersRef.current.timeTravel = null;
    }

    if (!layers.timeTravel) return;

    const slice = timeSlices[timeIndex];
    if (!slice?.points) return;

    const heat = L.heatLayer(slice.points, {
      radius: 16,
      blur: 20,
      maxZoom: 14,
      max: 1.0,
      gradient: {
        0.2: '#3b82f6',
        0.4: '#06b6d4',
        0.6: '#10b981',
        0.8: '#f59e0b',
        1.0: '#f43f5e'
      }
    });

    heat.addTo(map);
    layersRef.current.timeTravel = heat;
  }, [timeSlices, timeIndex, layers.timeTravel]);

  // ─── Police Coverage Layer ─────────────────────────
  useEffect(() => {
    const map = mapInstance.current;
    if (!map) return;

    if (layersRef.current.police) {
      map.removeLayer(layersRef.current.police);
      layersRef.current.police = null;
    }

    if (!layers.police) return;

    const policeLayers = [];
    const coverageData = hotspots?.coverage_analysis;

    // Existing police stations (from OSM)
    const stations = coverageData?.existing_stations || policeStations || [];
    stations.forEach(station => {
      // 🚨 HARDCORE SECURITY FILTER 🚨
      if (!station || typeof station.lat !== 'number' || typeof station.lon !== 'number' || isNaN(station.lat) || isNaN(station.lon)) return;
      if (Math.abs(station.lat) < 1 || Math.abs(station.lon) < 1) return;

      // Strict LA Geofence
      if (station.lat < 33.3 || station.lat > 35.0 || station.lon < -119.5 || station.lon > -117.5) return;

      const marker = L.marker([station.lat, station.lon], {
        icon: L.divIcon({
          className: 'police-station-icon',
          html: `<div class="marker-icon-shield">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
            </svg>
          </div>`,
          iconSize: [36, 36],
          iconAnchor: [18, 18]
        })
      });
      marker.bindPopup(`
        <div class="popup-title">${station.name || 'Police Station'}</div>
        <div class="popup-row"><span class="popup-label">Type</span><span class="popup-value">Existing (OSM)</span></div>
        <div class="popup-row"><span class="popup-label">Lon</span><span class="popup-value">${station.lon.toFixed(5)}</span></div>
      `, { maxWidth: 250 });

      // 3km coverage radius
      const circle = L.circle([station.lat, station.lon], {
        radius: 3000,
        color: '#3b82f6',
        weight: 1,
        opacity: 0.4,
        fillColor: '#3b82f6',
        fillOpacity: 0.06,
        dashArray: '5 5'
      });

      policeLayers.push(marker);
      policeLayers.push(circle);
    });

    // Proposed new stations (uncovered high-risk zones)
    const proposed = (coverageData?.proposed_stations || []).filter(p => {
      if (!p || typeof p.lat !== 'number' || typeof p.lon !== 'number') return false;
      // Filter out points near [0,0] or outside the LA region strictly
      const isNearZero = Math.abs(p.lat) < 0.1 && Math.abs(p.lon) < 0.1;
      const isOutsideLA = p.lat < 33.3 || p.lat > 35.0 || p.lon < -119.5 || p.lon > -117.5;
      return !isNearZero && !isOutsideLA;
    });

    proposed.forEach((p, idx) => {
      const marker = L.marker([p.lat, p.lon], {
        icon: L.divIcon({
          className: 'police-station-icon',
          html: `<div class="marker-icon-target">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
              <circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="3"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="M2 12h2"/><path d="M20 12h2"/>
            </svg>
            <div class="pulse-ring"></div>
          </div>`,
          iconSize: [40, 40],
          iconAnchor: [20, 20]
        })
      });

      marker.bindPopup(`
        <div class="popup-title" style="color:#10b981; display:flex; align-items:center; gap:8px;">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="3"/></svg>
          Proposed Station #${idx + 1}
          <span style="margin-left:auto;font-size:10px;opacity:0.7">${p.type === 'proactive' ? 'PREDICTIVE' : 'REACTIVE'}</span>
        </div>
        <div class="popup-row"><span class="popup-label">GPS</span><span class="popup-value">${p.lat.toFixed(5)}, ${p.lon.toFixed(5)}</span></div>
        <div class="popup-row"><span class="popup-label">Priority Score</span><span class="popup-value" style="color:#f59e0b;font-weight:700">${p.priority_score?.toFixed(1) || '—'}</span></div>
        <div class="popup-row"><span class="popup-label">Risk</span><span class="popup-value">${p.raw_risk || '—'} → <b>${p.adjusted_risk || '—'}</b> (×${p.distance_factor || '—'})</span></div>
        <div class="popup-row"><span class="popup-label">Nearest Station</span><span class="popup-value">${p.distance_km?.toFixed(1) || '—'} km</span></div>
        <div class="popup-row"><span class="popup-label">Reason</span><span class="popup-value" style="font-size:10px">${p.reason}</span></div>
      `, { maxWidth: 320 });

      // Proposed coverage radius
      const circle = L.circle([p.lat, p.lon], {
        radius: 3000,
        color: '#10b981',
        weight: 2,
        opacity: 0.6,
        fillColor: '#10b981',
        fillOpacity: 0.08,
        dashArray: '8 4'
      });

      policeLayers.push(marker);
      policeLayers.push(circle);
    });

    const group = L.layerGroup(policeLayers);
    group.addTo(map);
    layersRef.current.police = group;
  }, [policeStations, hotspots, layers.police]);

  return (
    <div className="map-container">
      <div ref={mapRef} style={{ width: '100%', height: '100%' }} />
    </div>
  );
}
