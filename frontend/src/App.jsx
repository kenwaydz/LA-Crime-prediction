import React, { useEffect } from 'react';
import useCrimeStore from './store';
import CrimeMap from './components/CrimeMap';
import Sidebar from './components/Sidebar';
import AnalyticsPage from './components/AnalyticsPage';
import { Sun, Moon, Download, Thermometer, AlertTriangle, BarChart3, Map, Shield, Search, Play, Pause } from 'lucide-react';

export default function App() {
  const {
    loading, loadingMsg, loadInitialData,
    crimes, heatmapData, hotspots, riskGrid,
    layers, toggleLayer, timeSlices, timeIndex,
    setTimeIndex, isPlaying, setIsPlaying,
    searchQuery, handleSearch,
    theme, setTheme, mapStyle,
    activeView, setActiveView
  } = useCrimeStore();

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    loadInitialData();
  }, []);

  useEffect(() => {
    if (!isPlaying || timeSlices.length === 0) return;
    const interval = setInterval(() => {
      const current = useCrimeStore.getState().timeIndex;
      if (current >= timeSlices.length - 1) {
        setIsPlaying(false);
        setTimeIndex(0);
      } else {
        setTimeIndex(current + 1);
      }
    }, 800);
    return () => clearInterval(interval);
  }, [isPlaying, timeSlices.length]);

  if (loading) {
    return (
      <div className="loading-screen">
        <div className="loading-spinner" />
        <div className="loading-text">{loadingMsg}</div>
        <div className="loading-subtext">Initializing ML models and GIS layers...</div>
      </div>
    );
  }

  const isAnalytics = activeView === 'analytics';

  return (
    <div className="app-layout">
      {!isAnalytics && <Sidebar />}
      <div className="app-main">
        <header className="app-header">
          <div className="app-logo">
            <div className="logo-icon">
              <Shield size={18} color="white" />
            </div>
            <div className="logo-text">
              <span>CrimeIntel</span> GIS Platform
            </div>
          </div>

          {!isAnalytics && (
            <div className="search-container">
              <span className="search-icon">
                <Search size={14} />
              </span>
              <input
                id="global-search"
                className="search-input"
                type="text"
                placeholder="Search crimes by location, type, keyword..."
                value={searchQuery}
                onChange={e => handleSearch(e.target.value)}
              />
            </div>
          )}

          <div className="header-controls">
            {/* View Toggle */}
            <div className="view-toggle">
              <button
                className={`view-toggle-btn ${!isAnalytics ? 'active' : ''}`}
                onClick={() => setActiveView('map')}
                id="view-map"
              >
                <Map size={14} /> Map
              </button>
              <button
                className={`view-toggle-btn ${isAnalytics ? 'active' : ''}`}
                onClick={() => setActiveView('analytics')}
                id="view-analytics"
              >
                <BarChart3 size={14} /> Analytics
              </button>
            </div>

            {!isAnalytics && (
              <>
                <button
                  className={`header-btn ${layers.heatmap ? 'active' : ''}`}
                  onClick={() => toggleLayer('heatmap')}
                  id="heatmap-toggle"
                >
                  <Thermometer size={14} /> Heatmap
                </button>
                <button
                  className={`header-btn ${layers.risk ? 'active' : ''}`}
                  onClick={() => toggleLayer('risk')}
                  id="risk-toggle"
                >
                  <AlertTriangle size={14} /> Risk Map
                </button>
                <button
                  className={`header-btn ${layers.police ? 'active' : ''}`}
                  onClick={() => toggleLayer('police')}
                  id="police-toggle"
                >
                  <Shield size={14} /> Police
                </button>
              </>
            )}
            <button
              className="header-btn theme-toggle"
              onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
              id="theme-toggle"
              title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
            >
              {theme === 'dark' ? <Sun size={14} /> : <Moon size={14} />}
              {theme === 'dark' ? 'Light' : 'Dark'}
            </button>
            <ExportMenu />
          </div>
        </header>

        {isAnalytics ? (
          <AnalyticsPage />
        ) : (
          <div className="map-wrapper">
            <CrimeMap />
            {layers.timeTravel && timeSlices.length > 0 && (
              <div className="timeline-bar">
                <button
                  className="timeline-play-btn"
                  onClick={() => setIsPlaying(!isPlaying)}
                  id="timeline-play"
                >
                  {isPlaying ? <Pause size={14} /> : <Play size={14} fill="currentColor" />}
                </button>
                <input
                  type="range"
                  className="timeline-slider"
                  min={0}
                  max={Math.max(timeSlices.length - 1, 0)}
                  value={timeIndex}
                  onChange={e => { setTimeIndex(Number(e.target.value)); setIsPlaying(false); }}
                  id="timeline-slider"
                />
                <span className="timeline-label">
                  {timeSlices[timeIndex]?.period || '—'}
                </span>
                <span className="timeline-count">
                  {(timeSlices[timeIndex]?.count || 0).toLocaleString()} crimes
                </span>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function ExportMenu() {
  const [open, setOpen] = React.useState(false);
  return (
    <div className="export-menu">
      <button className="header-btn" onClick={() => setOpen(!open)} id="export-btn">
        <Download size={14} /> Export
      </button>
      {open && (
        <div className="export-dropdown animate-fade-in">
          <a className="export-option" href="/api/export/geojson" download onClick={() => setOpen(false)}>
            📍 Export GeoJSON
          </a>
          <a className="export-option" href="/api/export/csv" download onClick={() => setOpen(false)}>
            📊 Export CSV
          </a>
        </div>
      )}
    </div>
  );
}
