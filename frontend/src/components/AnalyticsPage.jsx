import React, { useState, useMemo } from 'react';
import {
  AreaChart, Area, BarChart, Bar, LineChart, Line,
  XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
  PieChart, Pie, Cell, Legend
} from 'recharts';
import { Zap, Activity, BarChart3, TrendingUp, AlertTriangle } from 'lucide-react';
import useCrimeStore from '../store';

const COLORS = ['#3b82f6','#f43f5e','#f59e0b','#10b981','#8b5cf6','#06b6d4','#f97316','#ec4899'];

function tipStyle(isDark) {
  return {
    contentStyle: {
      background: isDark ? '#1a2235' : '#fff',
      border: `1px solid ${isDark ? 'rgba(148,163,184,0.12)' : 'rgba(15,23,42,0.08)'}`,
      borderRadius: 10, fontSize: 12, padding: '8px 12px',
      color: isDark ? '#f1f5f9' : '#0f172a',
      boxShadow: isDark ? '0 8px 24px rgba(0,0,0,0.4)' : '0 8px 24px rgba(0,0,0,0.08)',
    },
    itemStyle: { color: isDark ? '#94a3b8' : '#475569', fontSize: 12 },
    labelStyle: { color: isDark ? '#f1f5f9' : '#0f172a', fontWeight: 600, fontSize: 12 },
  };
}

export default function AnalyticsPage() {
  const { stats, temporal, timeline, theme } = useCrimeStore();
  const isDark = theme === 'dark';
  const tt = tipStyle(isDark);
  const gc = isDark ? 'rgba(148,163,184,0.06)' : 'rgba(15,23,42,0.04)';
  const tc = isDark ? '#64748b' : '#94a3b8';
  const fmtK = v => v >= 1000 ? `${(v/1000).toFixed(1)}k` : v;

  if (!stats) {
    return (
      <div className="ap-page">
        <div className="ap-loading">
          <div className="loading-spinner" />
          <p>Loading analytics data...</p>
        </div>
      </div>
    );
  }

  const riskIndex = stats.severity
    ? Math.round((stats.severity.violent || 0) / stats.total_crimes * 100) : 0;
  const riskLevel = riskIndex > 30 ? 'critical' : riskIndex > 20 ? 'high' : riskIndex > 10 ? 'medium' : 'low';

  const sevData = [
    { name: 'Violent', value: stats.severity?.violent || 0 },
    { name: 'Property', value: stats.severity?.property || 0 },
    { name: 'Other', value: stats.severity?.other || 0 },
  ];
  const sevColors = ['#f43f5e','#f59e0b','#3b82f6'];

  return (
    <div className="ap-page">
      {/* Row 1: Metric Cards */}
      <div className="ap-metrics">
        <MetricCard color="blue" value={stats.total_crimes?.toLocaleString()} label="Total Crimes" />
        <MetricCard color="rose" value={(stats.severity?.violent || 0).toLocaleString()} label="Violent Crimes" />
        <MetricCard color="emerald" value={stats.daily_average} label="Daily Average" />
        <MetricCard color="amber" value={`${riskIndex}%`} label="Violence Index" risk={riskLevel} riskPct={riskIndex} />
      </div>

      {/* Row 2: Top Crimes + Top Areas + Severity */}
      <div className="ap-row3">
        {/* Top Crimes */}
        <div className="ap-card">
          <div className="ap-card-head">
            <h3>Top Crime Categories</h3>
            <span className="ap-badge">{stats.top_crimes?.length || 0} types</span>
          </div>
          <div className="ap-card-body">
            {stats.top_crimes?.slice(0, 10).map((c, i) => {
              const max = stats.top_crimes[0]?.count || 1;
              return (
                <div key={i} className="ap-bar-item">
                  <div className="ap-bar-top">
                    <span className="ap-bar-label">{c.name}</span>
                    <span className="ap-bar-val">{c.count.toLocaleString()}</span>
                  </div>
                  <div className="ap-bar-track">
                    <div className="ap-bar-fill" style={{ width: `${(c.count/max*100)}%`, background: COLORS[i%COLORS.length] }} />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Top Areas */}
        <div className="ap-card">
          <div className="ap-card-head">
            <h3>Top Areas by Volume</h3>
          </div>
          <div className="ap-card-body">
            {stats.top_areas?.slice(0, 10).map((a, i) => {
              const max = stats.top_areas[0]?.count || 1;
              const pct = stats.total_crimes ? (a.count / stats.total_crimes * 100).toFixed(1) : 0;
              return (
                <div key={i} className="ap-bar-item">
                  <div className="ap-bar-top">
                    <span className="ap-bar-label">{a.name}</span>
                    <span className="ap-bar-pct">{pct}%</span>
                  </div>
                  <div className="ap-bar-track">
                    <div className="ap-bar-fill ap-grad" style={{ width: `${(a.count/max*100)}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Severity Donut */}
        <div className="ap-card">
          <div className="ap-card-head">
            <h3>Severity Breakdown</h3>
          </div>
          <div className="ap-card-body ap-sev-layout">
            <div className="ap-sev-chart">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={sevData} cx="50%" cy="50%" innerRadius={50} outerRadius={80}
                    paddingAngle={3} dataKey="value" strokeWidth={0}>
                    {sevData.map((_, i) => <Cell key={i} fill={sevColors[i]} />)}
                  </Pie>
                  <Tooltip {...tt} formatter={v => [v.toLocaleString(), 'Incidents']} />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <div className="ap-sev-legend">
              {sevData.map((s, i) => {
                const pct = stats.total_crimes ? ((s.value / stats.total_crimes) * 100).toFixed(1) : 0;
                return (
                  <div key={s.name} className="ap-sev-row">
                    <div className="ap-sev-dot" style={{ background: sevColors[i] }} />
                    <div className="ap-sev-info">
                      <span className="ap-sev-name">{s.name}</span>
                      <span className="ap-sev-count">{s.value.toLocaleString()}</span>
                    </div>
                    <span className="ap-sev-pct">{pct}%</span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      {/* Row 3: Temporal Charts */}
      <div className="ap-row2">
        <TemporalCard temporal={temporal} timeline={timeline} gc={gc} tc={tc} tt={tt} fmtK={fmtK} />
        <SmartChartBuilder stats={stats} temporal={temporal} gc={gc} tc={tc} tt={tt} fmtK={fmtK} />
      </div>
    </div>
  );
}

/* ─── Metric Card ─────────────────────────────── */
function MetricCard({ color, value, label, risk, riskPct }) {
  return (
    <div className={`ap-metric ${color}`}>
      <div className="ap-metric-val">{value}</div>
      <div className="ap-metric-label">{label}</div>
      {risk && (
        <div className="ap-metric-risk">
          <div className={`ap-metric-risk-fill ${risk}`} style={{ width: `${riskPct}%` }} />
        </div>
      )}
    </div>
  );
}

/* ─── Temporal Card ───────────────────────────── */
function TemporalCard({ temporal, timeline, gc, tc, tt, fmtK }) {
  const [tab, setTab] = useState('hourly');
  const { theme } = useCrimeStore();

  return (
    <div className="ap-card">
      <div className="ap-card-head">
        <h3>Temporal Patterns</h3>
        <div className="ap-tabs">
          {['hourly','weekly','monthly','trend'].map(t => (
            <button key={t} className={`ap-tab ${tab===t?'active':''}`} onClick={() => setTab(t)}>
              {t.charAt(0).toUpperCase()+t.slice(1)}
            </button>
          ))}
        </div>
      </div>
      <div className="ap-card-body">
        <div className="ap-chart-lg">
          {tab === 'hourly' && temporal?.hourly && (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={temporal.hourly} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                <defs>
                  <linearGradient id="gB2" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.2} />
                    <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke={gc} vertical={false} />
                <XAxis dataKey="hour" tick={{ fontSize: 11, fill: tc }} tickFormatter={h => `${h}:00`} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: tc }} width={42} tickFormatter={fmtK} axisLine={false} tickLine={false} />
                <Tooltip {...tt} labelFormatter={v => `${v}:00`} />
                <Area type="monotone" dataKey="count" stroke="#3b82f6" strokeWidth={2.5} fill="url(#gB2)" dot={false}
                  activeDot={{ r: 4, fill: '#3b82f6', stroke: '#fff', strokeWidth: 2 }} />
              </AreaChart>
            </ResponsiveContainer>
          )}
          {tab === 'weekly' && temporal?.day_of_week && (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={temporal.day_of_week} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={gc} vertical={false} />
                <XAxis dataKey="day" tick={{ fontSize: 11, fill: tc }} tickFormatter={d => d.slice(0,3)} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: tc }} width={42} tickFormatter={fmtK} axisLine={false} tickLine={false} />
                <Tooltip {...tt} />
                <Bar dataKey="count" name="Crimes" radius={[6,6,0,0]} maxBarSize={36}>
                  {temporal.day_of_week.map((_,i) => <Cell key={i} fill={COLORS[i%COLORS.length]} fillOpacity={0.85} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
          {tab === 'monthly' && temporal?.monthly && (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={temporal.monthly} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={gc} vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: tc }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: tc }} width={42} tickFormatter={fmtK} axisLine={false} tickLine={false} />
                <Tooltip {...tt} />
                <Bar dataKey="count" name="Crimes" fill="#8b5cf6" radius={[6,6,0,0]} fillOpacity={0.85} maxBarSize={36} />
              </BarChart>
            </ResponsiveContainer>
          )}
          {tab === 'trend' && timeline?.length > 0 && (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={timeline.slice(-24)} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={gc} vertical={false} />
                <XAxis dataKey="period" tick={{ fontSize: 10, fill: tc }} tickFormatter={p => p.slice(-5)} interval={2} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: tc }} width={42} tickFormatter={fmtK} axisLine={false} tickLine={false} />
                <Tooltip {...tt} />
                <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11, paddingTop: 4 }} />
                <Line type="monotone" dataKey="violent" stroke="#f43f5e" strokeWidth={2.5} dot={false} name="Violent" />
                <Line type="monotone" dataKey="property" stroke="#f59e0b" strokeWidth={2.5} dot={false} name="Property" />
                <Line type="monotone" dataKey="other" stroke="#3b82f6" strokeWidth={2.5} dot={false} name="Other" />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>
    </div>
  );
}

/* ─── Smart Chart Builder ─────────────────────── */
const X_OPT = [
  { value: 'hour', label: 'Hour of Day', type: 'time' },
  { value: 'day_of_week', label: 'Day of Week', type: 'category' },
  { value: 'month', label: 'Month', type: 'time' },
  { value: 'crime_type', label: 'Crime Type (Top 10)', type: 'category' },
  { value: 'area', label: 'Area (Top 10)', type: 'category' },
  { value: 'severity', label: 'Severity', type: 'proportion' },
];

function SmartChartBuilder({ stats, temporal, gc, tc, tt, fmtK }) {
  const [xAxis, setXAxis] = useState('crime_type');
  const [yAxis, setYAxis] = useState('count');

  const xConf = X_OPT.find(o => o.value === xAxis);
  const chartType = useMemo(() => {
    if (!xConf) return 'bar';
    if (xConf.type === 'time') return 'line';
    if (xConf.type === 'proportion') return 'pie';
    return 'bar';
  }, [xConf]);

  const data = useMemo(() => {
    if (!stats && !temporal) return [];
    switch (xAxis) {
      case 'hour': return temporal?.hourly?.map(d => ({ name: `${d.hour}:00`, value: d.count })) || [];
      case 'day_of_week': return temporal?.day_of_week?.map(d => ({ name: d.day?.slice(0,3), value: d.count })) || [];
      case 'month': return temporal?.monthly?.map(d => ({ name: d.month, value: d.count })) || [];
      case 'crime_type': return stats?.top_crimes?.slice(0,10).map(d => ({
        name: d.name?.length > 20 ? d.name.slice(0,18)+'…' : d.name, value: d.count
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
    if (yAxis === 'percentage' && data.length) {
      const total = data.reduce((s, d) => s + d.value, 0);
      return data.map(d => ({ ...d, value: total ? +((d.value/total)*100).toFixed(1) : 0 }));
    }
    return data;
  }, [data, yAxis]);

  const fmtV = v => yAxis === 'percentage' ? `${v}%` : fmtK(v);

  return (
    <div className="ap-card">
      <div className="ap-card-head">
        <h3><Zap size={18} style={{marginRight: 8, verticalAlign: 'middle', color: '#f59e0b'}} /> Smart Chart Builder</h3>
        <span className="ap-badge">
          {chartType === 'line' ? '📈 Line' : chartType === 'bar' ? '📊 Bar' : '🍩 Donut'} — Auto
        </span>
      </div>
      <div className="ap-card-body">
        <div className="ap-builder-controls">
          <div className="ap-builder-field">
            <label>X-Axis</label>
            <select value={xAxis} onChange={e => setXAxis(e.target.value)}>
              {X_OPT.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          </div>
          <div className="ap-builder-field">
            <label>Y-Axis</label>
            <select value={yAxis} onChange={e => setYAxis(e.target.value)}>
              <option value="count">Count</option>
              <option value="percentage">Percentage</option>
            </select>
          </div>
        </div>
        <div className="ap-chart-lg">
          {processed.length === 0 ? (
            <div className="ap-empty">No data available</div>
          ) : chartType === 'line' ? (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={processed} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                <defs>
                  <linearGradient id="gSm" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.2} />
                    <stop offset="95%" stopColor="#06b6d4" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke={gc} vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: tc }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: tc }} width={42} tickFormatter={fmtV} axisLine={false} tickLine={false} />
                <Tooltip {...tt} />
                <Area type="monotone" dataKey="value" stroke="#06b6d4" strokeWidth={2.5} fill="url(#gSm)" dot={false} />
              </AreaChart>
            </ResponsiveContainer>
          ) : chartType === 'bar' ? (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={processed} layout="vertical" margin={{ top: 0, right: 16, left: 4, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={gc} horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11, fill: tc }} tickFormatter={fmtV} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="name" tick={{ fontSize: 10, fill: tc }} width={110} axisLine={false} tickLine={false} />
                <Tooltip {...tt} />
                <Bar dataKey="value" radius={[0,6,6,0]} maxBarSize={22}>
                  {processed.map((_,i) => <Cell key={i} fill={COLORS[i%COLORS.length]} fillOpacity={0.85} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={processed} cx="50%" cy="50%" innerRadius={50} outerRadius={80}
                  paddingAngle={3} dataKey="value" strokeWidth={0}
                  label={({ name, percent }) => `${name} ${(percent*100).toFixed(0)}%`} labelLine={false}>
                  {processed.map((_,i) => <Cell key={i} fill={COLORS[i%COLORS.length]} />)}
                </Pie>
                <Tooltip {...tt} />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>
    </div>
  );
}
