/**
 * Zustand Global Store — Crime Intelligence Platform
 * Replaces prop drilling in App.jsx with centralized state management.
 */
import { create } from 'zustand';
import {
  fetchStats, fetchCrimeTypes, fetchAreas, fetchCrimes, fetchHeatmap,
  fetchHotspots, fetchRiskMap, fetchInsights, fetchTemporal,
  fetchTimeline, fetchTimeSlices, searchCrimes, fetchViewportCrimes,
  fetchPoliceStations, fetchPoliceCoverage
} from './api';

const useCrimeStore = create((set, get) => ({
  // ─── Loading State ────────────────────────────────
  loading: true,
  loadingMsg: 'Connecting to Crime Intelligence Platform...',

  // ─── Data ─────────────────────────────────────────
  stats: null,
  crimeTypes: [],
  areas: [],
  crimes: null,
  heatmapData: [],
  hotspots: null,
  riskGrid: [],
  insights: [],
  temporal: null,
  timeline: [],
  timeSlices: [],
  policeStations: [],
  policeCoverage: null,

  // All points (compact format for 1M rendering)
  allPoints: null,       // { lats: Float64Array, lons: Float64Array, severity: Uint8Array, total: number }
  allPointsLoading: false,

  // ─── UI State ─────────────────────────────────────
  layers: {
    points: true, heatmap: false, clusters: true, risk: false, timeTravel: false, police: false
  },
  filters: {
    crime_type: '', area: '', date_from: '', date_to: '', severity: ''
  },
  activeTab: 'filters',
  activeView: 'map',
  searchQuery: '',
  timeIndex: 0,
  isPlaying: false,

  // ─── Theme ────────────────────────────────────────
  theme: localStorage.getItem('crime-theme') || 'dark',
  mapStyle: localStorage.getItem('crime-map-style') || 'dark',

  // ─── Actions ──────────────────────────────────────

  setTheme: (theme) => {
    localStorage.setItem('crime-theme', theme);
    document.documentElement.setAttribute('data-theme', theme);
    set({ theme });
  },

  setMapStyle: (style) => {
    localStorage.setItem('crime-map-style', style);
    set({ mapStyle: style });
  },

  setActiveTab: (tab) => set({ activeTab: tab }),
  setActiveView: (view) => set({ activeView: view }),
  setTimeIndex: (idx) => set({ timeIndex: idx }),
  setIsPlaying: (val) => set({ isPlaying: typeof val === 'function' ? val(get().isPlaying) : val }),

  toggleLayer: (layer) => set((state) => {
    const current = state.layers;
    // If turning ON timeTravel, turn OFF everything else
    if (layer === 'timeTravel' && !current.timeTravel) {
      return { layers: { points: false, heatmap: false, clusters: false, risk: false, timeTravel: true } };
    }
    // If turning ON any other layer, turn OFF timeTravel
    if (layer !== 'timeTravel' && !current[layer]) {
      return { layers: { ...current, [layer]: true, timeTravel: false } };
    }
    return { layers: { ...current, [layer]: !current[layer] } };
  }),

  // ─── Data Loading ─────────────────────────────────

  loadInitialData: async () => {
    try {
      set({ loadingMsg: 'Loading crime statistics...' });
      const [statsRes, typesRes, areasRes] = await Promise.all([
        fetchStats(), fetchCrimeTypes(), fetchAreas()
      ]);
      set({
        stats: statsRes.data,
        crimeTypes: typesRes.data.crime_types || [],
        areas: areasRes.data.areas || []
      });

      set({ loadingMsg: 'Loading map data...' });
      const [crimesRes, heatRes, hotspotsRes] = await Promise.all([
        fetchCrimes({ limit: 15000 }), fetchHeatmap({ sample_size: 100000 }), fetchHotspots()
      ]);
      set({
        crimes: crimesRes.data,
        heatmapData: heatRes.data.points || [],
        hotspots: hotspotsRes.data
      });

      set({ loadingMsg: 'Loading AI models...' });
      const [riskRes, insightRes, tempRes, tlRes] = await Promise.all([
        fetchRiskMap(), fetchInsights(), fetchTemporal(), fetchTimeline()
      ]);
      set({
        riskGrid: riskRes.data.grid || [],
        insights: insightRes.data.insights || [],
        temporal: tempRes.data,
        timeline: tlRes.data.data || [],
        loading: false
      });

      // Time slices + police stations in background
      fetchTimeSlices()
        .then(r => set({ timeSlices: r.data.slices || [] }))
        .catch(() => {});

      fetchPoliceStations()
        .then(r => set({ policeStations: r.data.stations || [] }))
        .catch(() => {});

    } catch (err) {
      console.error('Failed to load data:', err);
      set({ loadingMsg: '⚠ Connection failed. Make sure the backend is running on port 8000.' });
    }
  },

  // ─── Filter Application ───────────────────────────

  applyFilters: async (newFilters) => {
    set({ filters: newFilters });
    try {
      const res = await fetchCrimes({ ...newFilters, limit: 3000 });
      set({ crimes: res.data });
    } catch (err) {
      console.error('Filter error:', err);
    }
  },

  resetFilters: async () => {
    const empty = { crime_type: '', area: '', date_from: '', date_to: '', severity: '' };
    set({ filters: empty });
    try {
      const res = await fetchCrimes({ limit: 3000 });
      set({ crimes: res.data });
    } catch (err) {
      console.error('Reset error:', err);
    }
  },

  // ─── Search ───────────────────────────────────────

  handleSearch: async (q) => {
    set({ searchQuery: q });
    if (q.length < 2) {
      const res = await fetchCrimes({ limit: 3000 });
      set({ crimes: res.data });
      return;
    }
    try {
      const res = await searchCrimes(q);
      set({ crimes: res.data });
    } catch (err) {
      console.error('Search error:', err);
    }
  },

  // ─── Viewport Loading ─────────────────────────────

  loadViewportCrimes: async (bounds) => {
    try {
      const res = await fetchViewportCrimes(bounds);
      set({ crimes: res.data });
    } catch (err) {
      console.error('Viewport load error:', err);
    }
  },
}));

export default useCrimeStore;
