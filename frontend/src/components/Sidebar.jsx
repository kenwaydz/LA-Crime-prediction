import React, { useState } from 'react';
import useCrimeStore from '../store';
import { 
  Search, Brain, Layers, Filter, Activity, 
  AlertTriangle, Map, Navigation, Clock, 
  BarChart3, RefreshCw, Zap
} from 'lucide-react';

const TABS = [
  { key: 'filters', label: 'Filters', icon: Filter },
  { key: 'insights', label: 'AI Insights', icon: Brain },
  { key: 'layers', label: 'Layers', icon: Layers },
];

export default function Sidebar() {
  const { activeTab, setActiveTab, stats, setActiveView } = useCrimeStore();

  const riskIndex = stats?.severity
    ? Math.round((stats.severity.violent || 0) / stats.total_crimes * 100) : 0;
  const riskLevel = riskIndex > 30 ? 'critical' : riskIndex > 20 ? 'high' : riskIndex > 10 ? 'medium' : 'low';

  return (
    <aside className="app-sidebar">
      <div className="sidebar-header">
        <div className="sidebar-title">Command Center</div>
        {/* Quick Stats */}
        {stats && (
          <div className="stats-grid" style={{ marginBottom: 8 }}>
            <div className="stat-card blue">
              <div className="stat-value">{stats.total_crimes?.toLocaleString()}</div>
              <div className="stat-label">Total Crimes</div>
            </div>
            <div className="stat-card rose">
              <div className="stat-value">{(stats.severity?.violent || 0).toLocaleString()}</div>
              <div className="stat-label">Violent</div>
            </div>
            <div className="stat-card emerald">
              <div className="stat-value">{stats.daily_average}</div>
              <div className="stat-label">Daily Avg</div>
            </div>
            <div className="stat-card amber">
              <div className="stat-value">{riskIndex}%</div>
              <div className="stat-label">Violence</div>
              <div className="risk-meter">
                <div className={`risk-meter-fill ${riskLevel}`} style={{ width: `${riskIndex}%` }} />
              </div>
            </div>
          </div>
        )}
        <button className="sidebar-analytics-btn" onClick={() => setActiveView('analytics')}>
          <BarChart3 size={14} /> Open Full Analytics Dashboard
        </button>
        <div className="tab-bar">
          {TABS.map(t => (
            <button key={t.key}
              className={`tab-btn ${activeTab === t.key ? 'active' : ''}`}
              onClick={() => setActiveTab(t.key)}>
              <t.icon size={14} />
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <div className="sidebar-content">
        {activeTab === 'filters' && <FiltersTab />}
        {activeTab === 'insights' && <InsightsTab />}
        {activeTab === 'layers' && <LayersTab />}
      </div>
    </aside>
  );
}


/* ─── Filters Tab ───────────────────────────────────── */
function FiltersTab() {
  const { crimeTypes, areas, filters, applyFilters, resetFilters, crimes } = useCrimeStore();
  const [local, setLocal] = useState({ ...filters });
  const update = (key, val) => setLocal(prev => ({ ...prev, [key]: val }));
  const totalCrimes = crimes?.total || 0;

  return (
    <div className="animate-fade-in">
      <div className="card" style={{ marginBottom: 12 }}>
        <div className="card-header">
          <span className="card-title">Filter Crimes</span>
          <span className="badge info">{totalCrimes.toLocaleString()} results</span>
        </div>
        <div className="card-body">
          <div className="filter-group">
            <label className="filter-label">
              <Activity size={12} style={{marginRight: 6}} /> Crime Type
            </label>
            <select className="filter-select" value={local.crime_type}
              onChange={e => update('crime_type', e.target.value)}>
              <option value="">All Types</option>
              {crimeTypes.slice(0, 50).map(t => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>

          <div className="filter-group">
            <label className="filter-label">
              <Map size={12} style={{marginRight: 6}} /> Area
            </label>
            <select className="filter-select" value={local.area}
              onChange={e => update('area', e.target.value)}>
              <option value="">All Areas</option>
              {areas.map(a => <option key={a} value={a}>{a}</option>)}
            </select>
          </div>

          <div className="filter-group">
            <label className="filter-label">
              <AlertTriangle size={12} style={{marginRight: 6}} /> Severity
            </label>
            <select className="filter-select" value={local.severity}
              onChange={e => update('severity', e.target.value)}>
              <option value="">All Levels</option>
              <option value="violent">Violent (High)</option>
              <option value="property">Property</option>
              <option value="other">Other</option>
            </select>
          </div>

          <div className="filter-group">
            <label className="filter-label">
              <Clock size={12} style={{marginRight: 6}} /> Date Range
            </label>
            <div className="filter-row">
              <input type="date" className="filter-input" value={local.date_from}
                onChange={e => update('date_from', e.target.value)} />
              <input type="date" className="filter-input" value={local.date_to}
                onChange={e => update('date_to', e.target.value)} />
            </div>
          </div>

          <div className="filter-row" style={{ marginTop: 12 }}>
            <button className="filter-btn primary" onClick={() => applyFilters(local)}>
              <Zap size={14} /> Apply Filters
            </button>
            <button className="filter-btn secondary" onClick={() => { resetFilters(); setLocal({ crime_type: '', area: '', date_from: '', date_to: '', severity: '' }); }}>
              <RefreshCw size={14} /> Reset
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ─── Insights Tab ──────────────────────────────────── */
function InsightsTab() {
  const { insights } = useCrimeStore();

  if (!insights.length) return <div style={{ color: 'var(--text-muted)', padding: 20, fontSize: 13 }}>Generating insights...</div>;

  return (
    <div className="animate-fade-in">
      <div className="card-header" style={{ padding: '0 0 10px' }}>
        <span className="card-title">
          <Brain size={14} style={{marginRight: 6, verticalAlign: 'middle'}} /> AI Insights
        </span>
        <span className="badge info">{insights.length} findings</span>
      </div>
      {insights.map((ins, i) => (
        <div key={i} className={`insight-item ${ins.severity}`}>
          <div className="insight-title">{ins.title}</div>
          <div className="insight-message">{ins.message}</div>
        </div>
      ))}
    </div>
  );
}

/* ─── Layers Tab ────────────────────────────────────── */
function LayersTab() {
  const { layers, toggleLayer, mapStyle, setMapStyle } = useCrimeStore();

  const layerConfig = [
    { key: 'points', label: 'Recent Crime Points', desc: 'Detailed crime markers', icon: Navigation },
    { key: 'heatmap', label: 'Heatmap', desc: 'Density visualization', icon: Activity },
    { key: 'clusters', label: 'Hotspot Clusters', desc: 'DBSCAN detected zones', icon: Zap },
    { key: 'risk', label: 'Risk Prediction', desc: 'XGBoost risk grid', icon: AlertTriangle },
    { key: 'timeTravel', label: 'Time Travel', desc: 'Temporal analysis playback', icon: Clock },
  ];

  const mapStyles = [
    { key: 'dark', label: '🌑 Night Owl' },
    { key: 'light', label: '☀️ Street' },
    { key: 'satellite', label: '🛰️ Satellite' },
  ];

  return (
    <div className="animate-fade-in">
      <div className="card-header" style={{ padding: '0 0 10px' }}>
        <span className="card-title">
          <Layers size={14} style={{marginRight: 6, verticalAlign: 'middle'}} /> Map Layers
        </span>
      </div>
      <div className="layer-toggles">
        {layerConfig.map(l => (
          <div key={l.key} className={`layer-toggle ${layers[l.key] ? 'active' : ''}`}
            onClick={() => toggleLayer(l.key)}>
            <div className={`toggle-switch ${layers[l.key] ? 'on' : ''}`} />
            <div>
              <div className={`toggle-label ${layers[l.key] ? 'active' : ''}`}>
                <l.icon size={12} style={{marginRight: 6, verticalAlign: 'middle'}} />
                {l.label}
              </div>
              <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>{l.desc}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Map Style Selector */}
      <div className="card-header" style={{ padding: '16px 0 8px' }}>
        <span className="card-title">Map Style 🎨</span>
      </div>
      <div className="map-style-grid">
        {mapStyles.map(s => (
          <button
            key={s.key}
            className={`map-style-btn ${mapStyle === s.key ? 'active' : ''}`}
            onClick={() => setMapStyle(s.key)}
          >
            {s.label}
          </button>
        ))}
      </div>
    </div>
  );
}
