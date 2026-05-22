import axios from 'axios';

const API = axios.create({ baseURL: '/api', timeout: 120000 });

export const fetchCrimes = (params = {}) => API.get('/crimes', { params });
export const fetchCrimeTypes = () => API.get('/crime-types');
export const fetchAreas = () => API.get('/areas');
export const fetchDateRange = () => API.get('/date-range');
export const fetchHotspots = (params = {}) => API.get('/hotspots', { params });
export const fetchRiskMap = () => API.get('/risk-map');
export const fetchHeatmap = (params = {}) => API.get('/heatmap', { params });
export const fetchStats = () => API.get('/stats');
export const fetchTemporal = () => API.get('/temporal');
export const fetchTimeline = (granularity = 'monthly') => API.get('/timeline', { params: { granularity } });
export const fetchTimeSlices = () => API.get('/time-slices');
export const fetchInsights = () => API.get('/insights');
export const fetchAlerts = (threshold = 60) => API.get('/alerts', { params: { threshold } });
export const searchCrimes = (q) => API.get('/search', { params: { q } });
export const fetchHealth = () => API.get('/health');
export const retrain = () => API.post('/retrain');
export const fetchPoliceStations = () => API.get('/police-stations');
export const fetchPoliceCoverage = (params = {}) => API.get('/police-coverage', { params });

// Viewport-based crime loading — only fetch crimes visible on the map
export const fetchViewportCrimes = (bounds) => API.get('/viewport-crimes', {
  params: { south: bounds.south, north: bounds.north, west: bounds.west, east: bounds.east }
});

export default API;
