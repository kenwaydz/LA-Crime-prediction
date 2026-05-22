import React, { useState, useMemo } from 'react';
import {
  AreaChart, Area, BarChart, Bar, LineChart, Line,
  XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, PieChart, Pie, Cell, Legend
} from 'recharts';
import useCrimeStore from '../store';

const COLORS = ['#3b82f6', '#f43f5e', '#f59e0b', '#10b981', '#8b5cf6', '#06b6d4', '#f97316', '#ec4899'];

function useTooltipStyle() {
  const { theme } = useCrimeStore();
  const isDark = theme === 'dark';
  return {
    contentStyle: {
      background: isDark ? '#1a2235' : '#fff',
      border: `1px solid ${isDark ? 'rgba(148,163,184,0.1)' : 'rgba(15,23,42,0.08)'}`,
      borderRadius: 8, fontSize: 11,
      color: isDark ? '#f1f5f9' : '#0f172a',
      boxShadow: isDark ? '0 4px 12px rgba(0,0,0,0.4)' : '0 4px 12px rgba(0,0,0,0.08)',
      padding: '6px 10px',
    },
    itemStyle: { color: isDark ? '#94a3b8' : '#475569', fontSize: 11 },
    labelStyle: { color: isDark ? '#f1f5f9' : '#0f172a', fontWeight: 600, fontSize: 11 },
  };
}

export default function Charts({ temporal, timeline, stats }) {
  const [chartTab, setChartTab] = useState('hourly');
  const tooltipStyle = useTooltipStyle();
  const { theme } = useCrimeStore();
  const isDark = theme === 'dark';
  const gc = isDark ? 'rgba(148,163,184,0.06)' : 'rgba(15,23,42,0.04)';
  const tc = isDark ? '#64748b' : '#94a3b8';

  return (
    <>
      {/* Temporal Patterns */}
      <div className="card animate-fade-in">
        <div className="card-header">
          <span className="card-title">Temporal Patterns</span>
        </div>
        <div className="card-body">
          <div className="tab-bar" style={{ marginBottom: 6 }}>
            {['hourly', 'weekly', 'monthly', 'trend'].map(t => (
              <button key={t} className={`tab-btn ${chartTab === t ? 'active' : ''}`}
                onClick={() => setChartTab(t)}>
                {t.charAt(0).toUpperCase() + t.slice(1)}
              </button>
            ))}
          </div>

          {chartTab === 'hourly' && temporal?.hourly && (
            <div className="chart-container">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={temporal.hourly} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
                  <defs>
                    <linearGradient id="gB" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.25} />
                      <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke={gc} vertical={false} />
                  <XAxis dataKey="hour" tick={{ fontSize: 10, fill: tc }} tickFormatter={h => `${h}:00`} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 10, fill: tc }} width={40} tickFormatter={v => v >= 1000 ? `${(v/1000).toFixed(0)}k` : v} axisLine={false} tickLine={false} />
                  <Tooltip {...tooltipStyle} labelFormatter={v => `${v}:00`} />
                  <Area type="monotone" dataKey="count" stroke="#3b82f6" strokeWidth={2} fill="url(#gB)" name="Crimes" dot={false} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}

          {chartTab === 'weekly' && temporal?.day_of_week && (
            <div className="chart-container">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={temporal.day_of_week} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gc} vertical={false} />
                  <XAxis dataKey="day" tick={{ fontSize: 10, fill: tc }} tickFormatter={d => d.slice(0,3)} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 10, fill: tc }} width={40} tickFormatter={v => v >= 1000 ? `${(v/1000).toFixed(0)}k` : v} axisLine={false} tickLine={false} />
                  <Tooltip {...tooltipStyle} />
                  <Bar dataKey="count" name="Crimes" radius={[4,4,0,0]} maxBarSize={32}>
                    {temporal.day_of_week.map((_,i) => <Cell key={i} fill={COLORS[i%COLORS.length]} fillOpacity={0.8} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {chartTab === 'monthly' && temporal?.monthly && (
            <div className="chart-container">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={temporal.monthly} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gc} vertical={false} />
                  <XAxis dataKey="month" tick={{ fontSize: 10, fill: tc }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 10, fill: tc }} width={40} tickFormatter={v => v >= 1000 ? `${(v/1000).toFixed(0)}k` : v} axisLine={false} tickLine={false} />
                  <Tooltip {...tooltipStyle} />
                  <Bar dataKey="count" name="Crimes" fill="#8b5cf6" radius={[4,4,0,0]} fillOpacity={0.8} maxBarSize={32} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {chartTab === 'trend' && timeline?.length > 0 && (
            <div className="chart-container">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={timeline.slice(-24)} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gc} vertical={false} />
                  <XAxis dataKey="period" tick={{ fontSize: 9, fill: tc }} tickFormatter={p => p.slice(-5)} interval={2} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 10, fill: tc }} width={40} tickFormatter={v => v >= 1000 ? `${(v/1000).toFixed(0)}k` : v} axisLine={false} tickLine={false} />
                  <Tooltip {...tooltipStyle} />
                  <Line type="monotone" dataKey="violent" stroke="#f43f5e" strokeWidth={2} dot={false} name="Violent" />
                  <Line type="monotone" dataKey="property" stroke="#f59e0b" strokeWidth={2} dot={false} name="Property" />
                  <Line type="monotone" dataKey="other" stroke="#3b82f6" strokeWidth={2} dot={false} name="Other" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Severity Donut */}
      {stats?.severity && (
        <div className="card animate-fade-in">
          <div className="card-header">
            <span className="card-title">Severity Breakdown</span>
          </div>
          <div className="card-body">
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              <div style={{ width: 110, height: 110, flexShrink: 0 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={[
                        { name: 'Violent', value: stats.severity.violent || 0 },
                        { name: 'Property', value: stats.severity.property || 0 },
                        { name: 'Other', value: stats.severity.other || 0 },
                      ]}
                      cx="50%" cy="50%" innerRadius={30} outerRadius={48}
                      paddingAngle={3} dataKey="value" strokeWidth={0}
                    >
                      <Cell fill="#f43f5e" /><Cell fill="#f59e0b" /><Cell fill="#3b82f6" />
                    </Pie>
                    <Tooltip {...tooltipStyle} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div style={{ flex: 1 }}>
                {[
                  { label: 'Violent', color: '#f43f5e', value: stats.severity.violent || 0 },
                  { label: 'Property', color: '#f59e0b', value: stats.severity.property || 0 },
                  { label: 'Other', color: '#3b82f6', value: stats.severity.other || 0 },
                ].map(l => {
                  const pct = stats.total_crimes ? ((l.value / stats.total_crimes) * 100).toFixed(1) : 0;
                  return (
                    <div key={l.label} style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6 }}>
                      <div style={{ width: 8, height: 8, borderRadius: 2, background: l.color, flexShrink: 0 }} />
                      <span style={{ fontSize: 11, color: 'var(--text-secondary)', flex: 1 }}>{l.label}</span>
                      <span style={{ fontSize: 11, fontWeight: 700, color: 'var(--text-primary)' }}>{l.value.toLocaleString()}</span>
                      <span style={{ fontSize: 10, color: 'var(--text-muted)', width: 36, textAlign: 'right' }}>{pct}%</span>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Smart Chart Builder */}
      <SmartChartBuilder stats={stats} temporal={temporal} />
    </>
  );
}

/* ═══ SMART CHART BUILDER ═══ */

const X_OPTIONS = [
  { value: 'hour', label: 'Hour of Day', type: 'time' },
  { value: 'day_of_week', label: 'Day of Week', type: 'category' },
  { value: 'month', label: 'Month', type: 'time' },
  { value: 'crime_type', label: 'Crime Type (Top 10)', type: 'category' },
  { value: 'area', label: 'Area (Top 10)', type: 'category' },
  { value: 'severity', label: 'Severity', type: 'proportion' },
];

function SmartChartBuilder({ stats, temporal }) {
  const [xAxis, setXAxis] = useState('crime_type');
  const [yAxis, setYAxis] = useState('count');
  const [open, setOpen] = useState(true);
  const tooltipStyle = useTooltipStyle();
  const { theme } = useCrimeStore();
  const isDark = theme === 'dark';
  const gc = isDark ? 'rgba(148,163,184,0.06)' : 'rgba(15,23,42,0.04)';
  const tc = isDark ? '#64748b' : '#94a3b8';

  const xConf = X_OPTIONS.find(o => o.value === xAxis);
  const chartType = useMemo(() => {
    if (!xConf) return 'bar';
    if (xConf.type === 'time') return 'line';
    if (xConf.type === 'proportion') return 'pie';
    return 'bar';
  }, [xConf]);

  const chartData = useMemo(() => {
    if (!stats && !temporal) return [];
    switch (xAxis) {
      case 'hour': return temporal?.hourly?.map(d => ({ name: `${d.hour}:00`, value: d.count })) || [];
      case 'day_of_week': return temporal?.day_of_week?.map(d => ({ name: d.day?.slice(0,3), value: d.count })) || [];
      case 'month': return temporal?.monthly?.map(d => ({ name: d.month, value: d.count })) || [];
      case 'crime_type': return stats?.top_crimes?.slice(0,10).map(d => ({
        name: d.name?.length > 18 ? d.name.slice(0,16)+'…' : d.name, value: d.count
      })) || [];
      case 'area': return stats?.top_areas?.slice(0,10).map(d => ({ name: d.name, value: d.count })) || [];
      case 'severity':
        if (!stats?.severity) return [];
        return [
          { name: 'Violent', value: stats.severity.violent || 0 },
          { name: 'Property', value: stats.severity.property || 0 },
          { name: 'Other', value: stats.severity.other || 0 },
        ];
      default: return [];
    }
  }, [xAxis, stats, temporal]);

  const processed = useMemo(() => {
    if (yAxis === 'percentage' && chartData.length > 0) {
      const total = chartData.reduce((s, d) => s + d.value, 0);
      return chartData.map(d => ({ ...d, value: total ? +((d.value / total) * 100).toFixed(1) : 0 }));
    }
    return chartData;
  }, [chartData, yAxis]);

  const fmtVal = (v) => yAxis === 'percentage' ? `${v}%` : v >= 1000 ? `${(v/1000).toFixed(0)}k` : v;

  return (
    <div className="card animate-fade-in">
      <div className="card-header" style={{ cursor: 'pointer' }} onClick={() => setOpen(!open)}>
        <span className="card-title">⚡ Smart Chart Builder</span>
        <span style={{ fontSize: 10, color: 'var(--text-muted)', transform: open ? 'rotate(180deg)' : 'none', transition: '0.2s' }}>▼</span>
      </div>
      {open && (
        <div className="card-body">
          <div style={{ display: 'flex', gap: 6, marginBottom: 8 }}>
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: 9, fontWeight: 600, color: 'var(--text-muted)', marginBottom: 3, textTransform: 'uppercase', letterSpacing: '0.5px' }}>X-Axis</div>
              <select className="filter-select" value={xAxis} onChange={e => setXAxis(e.target.value)} style={{ fontSize: 11 }}>
                {X_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select>
            </div>
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: 9, fontWeight: 600, color: 'var(--text-muted)', marginBottom: 3, textTransform: 'uppercase', letterSpacing: '0.5px' }}>Y-Axis</div>
              <select className="filter-select" value={yAxis} onChange={e => setYAxis(e.target.value)} style={{ fontSize: 11 }}>
                <option value="count">Count</option>
                <option value="percentage">Percentage</option>
              </select>
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 8 }}>
            <span className="badge info" style={{ fontSize: 9 }}>
              {chartType === 'line' ? '📈 Line' : chartType === 'bar' ? '📊 Bar' : '🍩 Donut'} — Auto
            </span>
          </div>

          <div className="chart-container">
            {processed.length === 0 ? (
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)', fontSize: 12 }}>No data</div>
            ) : chartType === 'line' ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={processed} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
                  <defs>
                    <linearGradient id="gS" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.25} />
                      <stop offset="95%" stopColor="#06b6d4" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke={gc} vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 10, fill: tc }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 10, fill: tc }} width={40} tickFormatter={fmtVal} axisLine={false} tickLine={false} />
                  <Tooltip {...tooltipStyle} />
                  <Area type="monotone" dataKey="value" stroke="#06b6d4" strokeWidth={2} fill="url(#gS)" dot={false} />
                </AreaChart>
              </ResponsiveContainer>
            ) : chartType === 'bar' ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={processed} layout="vertical" margin={{ top: 0, right: 8, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gc} horizontal={false} />
                  <XAxis type="number" tick={{ fontSize: 10, fill: tc }} tickFormatter={fmtVal} axisLine={false} tickLine={false} />
                  <YAxis type="category" dataKey="name" tick={{ fontSize: 9, fill: tc }} width={85} axisLine={false} tickLine={false} />
                  <Tooltip {...tooltipStyle} />
                  <Bar dataKey="value" radius={[0,4,4,0]} maxBarSize={18}>
                    {processed.map((_,i) => <Cell key={i} fill={COLORS[i%COLORS.length]} fillOpacity={0.85} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={processed} cx="50%" cy="50%" innerRadius={35} outerRadius={55}
                    paddingAngle={3} dataKey="value" strokeWidth={0}>
                    {processed.map((_,i) => <Cell key={i} fill={COLORS[i%COLORS.length]} />)}
                  </Pie>
                  <Tooltip {...tooltipStyle} />
                  <Legend iconType="circle" iconSize={6} wrapperStyle={{ fontSize: 10 }} />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

/* ─── Top Crime Categories ─── */
export function TopCrimesCard({ stats }) {
  if (!stats?.top_crimes?.length) return null;
  const max = stats.top_crimes[0]?.count || 1;
  return (
    <div className="card animate-fade-in">
      <div className="card-header">
        <span className="card-title">Top Crime Categories</span>
        <span className="badge info">{stats.top_crimes.length}</span>
      </div>
      <div className="card-body compact-list">
        {stats.top_crimes.slice(0, 8).map((c, i) => (
          <div key={i} className="bar-row">
            <div className="bar-row-top">
              <span className="bar-row-label">{c.name}</span>
              <span className="bar-row-val">{c.count.toLocaleString()}</span>
            </div>
            <div className="bar-track">
              <div className="bar-fill" style={{ width: `${(c.count/max*100).toFixed(0)}%`, background: COLORS[i%COLORS.length] }} />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/* ─── Top Areas ─── */
export function TopAreasCard({ stats }) {
  if (!stats?.top_areas?.length) return null;
  const max = stats.top_areas[0]?.count || 1;
  return (
    <div className="card animate-fade-in">
      <div className="card-header">
        <span className="card-title">Top Areas</span>
      </div>
      <div className="card-body compact-list">
        {stats.top_areas.slice(0, 8).map((a, i) => {
          const pct = stats.total_crimes ? (a.count / stats.total_crimes * 100).toFixed(1) : 0;
          return (
            <div key={i} className="bar-row">
              <div className="bar-row-top">
                <span className="bar-row-label">{a.name}</span>
                <span className="bar-row-pct">{pct}%</span>
              </div>
              <div className="bar-track">
                <div className="bar-fill grad" style={{ width: `${(a.count/max*100).toFixed(0)}%` }} />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
