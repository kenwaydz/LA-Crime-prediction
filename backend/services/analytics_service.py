"""
Analytics Service - Statistics, temporal analysis, and AI-generated insights.
"""
import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Any
from collections import Counter

logger = logging.getLogger(__name__)

DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']


class AnalyticsService:
    """Service for computing statistics, temporal patterns, and AI insights."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, '_initialized'):
            self._stats_cache = None
            self._initialized = True

    # ─── SUMMARY STATISTICS ───────────────────────────────────────

    def compute_stats(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Compute overall crime statistics."""
        if self._stats_cache:
            return self._stats_cache

        logger.info("Computing statistics...")

        total = len(df)
        date_range = {
            'from': str(df['DATE OCC'].min().date()),
            'to': str(df['DATE OCC'].max().date())
        }

        # Crime type distribution
        crime_counts = df['Crm Cd Desc'].value_counts().head(20)
        top_crimes = [{'name': k, 'count': int(v)} for k, v in crime_counts.items()]

        # Area distribution
        area_counts = df['AREA NAME'].value_counts()
        top_areas = [{'name': k, 'count': int(v)} for k, v in area_counts.items()]

        # Severity breakdown
        severity = df['severity'].value_counts().to_dict()
        severity = {k: int(v) for k, v in severity.items()}

        # Status breakdown
        status = df['Status Desc'].value_counts().to_dict()
        status = {k: int(v) for k, v in status.items()}

        # Victim demographics
        sex_dist = df[df['Vict Sex'].isin(['M', 'F'])]['Vict Sex'].value_counts().to_dict()
        age_bins = pd.cut(df[df['Vict Age'] > 0]['Vict Age'],
                         bins=[0, 17, 25, 35, 50, 65, 100],
                         labels=['0-17', '18-25', '26-35', '36-50', '51-65', '65+'])
        age_dist = age_bins.value_counts().sort_index().to_dict()
        age_dist = {k: int(v) for k, v in age_dist.items()}

        # Weapon usage
        weapon_counts = df[df['Weapon Desc'] != 'NONE']['Weapon Desc'].value_counts().head(10)
        top_weapons = [{'name': k, 'count': int(v)} for k, v in weapon_counts.items()]

        # Monthly trend
        monthly = df.groupby([df['DATE OCC'].dt.to_period('M')]).size()
        monthly_trend = [
            {'month': str(k), 'count': int(v)}
            for k, v in monthly.items()
        ]

        # Daily average
        days_span = (df['DATE OCC'].max() - df['DATE OCC'].min()).days or 1
        daily_avg = round(total / days_span, 1)

        result = {
            'total_crimes': total,
            'date_range': date_range,
            'daily_average': daily_avg,
            'top_crimes': top_crimes,
            'top_areas': top_areas,
            'severity': severity,
            'status': status,
            'victim_sex': {k: int(v) for k, v in sex_dist.items()},
            'victim_age': age_dist,
            'top_weapons': top_weapons,
            'monthly_trend': monthly_trend
        }

        self._stats_cache = result
        return result

    # ─── TEMPORAL ANALYSIS ────────────────────────────────────────

    def compute_temporal(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Compute hourly, daily, and monthly crime patterns."""
        # Hourly distribution
        hourly = df['hour'].value_counts().sort_index()
        hourly_data = [{'hour': int(h), 'count': int(c)} for h, c in hourly.items()]

        # Day of week
        dow = df['day_of_week'].value_counts().sort_index()
        dow_data = [{'day': DAYS[int(d)], 'day_num': int(d), 'count': int(c)} for d, c in dow.items()]

        # Month
        monthly = df['month'].value_counts().sort_index()
        month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                       'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        monthly_data = [
            {'month': month_names[int(m) - 1], 'month_num': int(m), 'count': int(c)}
            for m, c in monthly.items()
        ]

        # Heatmap matrix (hour x day_of_week)
        pivot = df.groupby(['day_of_week', 'hour']).size().reset_index(name='count')
        heatmap_matrix = []
        for _, row in pivot.iterrows():
            heatmap_matrix.append({
                'day': DAYS[int(row['day_of_week'])],
                'hour': int(row['hour']),
                'count': int(row['count'])
            })

        # Year-over-year
        yearly = df['year'].value_counts().sort_index()
        yearly_data = [{'year': int(y), 'count': int(c)} for y, c in yearly.items()]

        return {
            'hourly': hourly_data,
            'day_of_week': dow_data,
            'monthly': monthly_data,
            'yearly': yearly_data,
            'heatmap_matrix': heatmap_matrix
        }

    # ─── TIMELINE DATA ────────────────────────────────────────────

    def compute_timeline(self, df: pd.DataFrame, granularity: str = 'monthly') -> List[Dict]:
        """Compute crime evolution timeline."""
        if granularity == 'daily':
            grouped = df.groupby(df['date_str']).agg(
                count=('DR_NO', 'size'),
                violent=('severity', lambda x: (x == 'violent').sum()),
                property=('severity', lambda x: (x == 'property').sum()),
            ).reset_index()
            grouped.columns = ['period', 'count', 'violent', 'property']
        elif granularity == 'weekly':
            df_copy = df.copy()
            df_copy['week'] = df_copy['DATE OCC'].dt.to_period('W').astype(str)
            grouped = df_copy.groupby('week').agg(
                count=('DR_NO', 'size'),
                violent=('severity', lambda x: (x == 'violent').sum()),
                property=('severity', lambda x: (x == 'property').sum()),
            ).reset_index()
            grouped.columns = ['period', 'count', 'violent', 'property']
        else:  # monthly
            df_copy = df.copy()
            df_copy['ym'] = df_copy['DATE OCC'].dt.to_period('M').astype(str)
            grouped = df_copy.groupby('ym').agg(
                count=('DR_NO', 'size'),
                violent=('severity', lambda x: (x == 'violent').sum()),
                property=('severity', lambda x: (x == 'property').sum()),
            ).reset_index()
            grouped.columns = ['period', 'count', 'violent', 'property']

        return [
            {
                'period': row['period'],
                'count': int(row['count']),
                'violent': int(row['violent']),
                'property': int(row['property']),
                'other': int(row['count'] - row['violent'] - row['property'])
            }
            for _, row in grouped.iterrows()
        ]

    # ─── AI INSIGHTS ──────────────────────────────────────────────

    def generate_insights(self, df: pd.DataFrame, clusters: List[Dict] = None) -> List[Dict]:
        """Generate AI-powered analytical insights from the data."""
        insights = []

        # 1. Overall trend analysis
        recent = df[df['DATE OCC'] >= df['DATE OCC'].max() - pd.Timedelta(days=30)]
        prev = df[
            (df['DATE OCC'] >= df['DATE OCC'].max() - pd.Timedelta(days=60)) &
            (df['DATE OCC'] < df['DATE OCC'].max() - pd.Timedelta(days=30))
        ]
        if len(prev) > 0:
            change = ((len(recent) - len(prev)) / len(prev)) * 100
            direction = "increased" if change > 0 else "decreased"
            insights.append({
                'type': 'trend',
                'severity': 'warning' if change > 10 else ('success' if change < -5 else 'info'),
                'title': 'Monthly Crime Trend',
                'message': f'Crime has {direction} by {abs(change):.1f}% in the last 30 days compared to the previous period.',
                'metric': round(change, 1)
            })

        # 2. Peak time analysis
        peak_hour = df['hour'].mode().iloc[0] if len(df) > 0 else 12
        period = "morning" if peak_hour < 12 else ("afternoon" if peak_hour < 17 else "evening/night")
        insights.append({
            'type': 'temporal',
            'severity': 'info',
            'title': 'Peak Crime Hours',
            'message': f'Most crimes occur around {peak_hour}:00 ({period}). Consider increased patrol during these hours.',
            'metric': int(peak_hour)
        })

        # 3. Most dangerous area
        area_violent = df[df['severity'] == 'violent']['AREA NAME'].value_counts()
        if len(area_violent) > 0:
            worst_area = area_violent.index[0]
            worst_count = int(area_violent.iloc[0])
            insights.append({
                'type': 'spatial',
                'severity': 'danger',
                'title': 'Highest Violent Crime Area',
                'message': f'{worst_area} has the highest violent crime count with {worst_count:,} incidents.',
                'metric': worst_count
            })

        # 4. Weekend vs weekday
        weekend = df[df['day_of_week'].isin([5, 6])]
        weekday = df[~df['day_of_week'].isin([5, 6])]
        wknd_daily = len(weekend) / 2 if len(weekend) > 0 else 0
        wkdy_daily = len(weekday) / 5 if len(weekday) > 0 else 0
        if wkdy_daily > 0:
            ratio = ((wknd_daily - wkdy_daily) / wkdy_daily) * 100
            insights.append({
                'type': 'temporal',
                'severity': 'info',
                'title': 'Weekend vs Weekday Pattern',
                'message': f'Weekend crime rate is {abs(ratio):.1f}% {"higher" if ratio > 0 else "lower"} than weekday average.',
                'metric': round(ratio, 1)
            })

        # 5. Emerging crime type
        recent_types = recent['Crm Cd Desc'].value_counts().head(3)
        if len(recent_types) > 0:
            top_recent = recent_types.index[0]
            insights.append({
                'type': 'pattern',
                'severity': 'warning',
                'title': 'Dominant Recent Crime Type',
                'message': f'"{top_recent}" is the most reported crime in the last 30 days with {int(recent_types.iloc[0]):,} incidents.',
                'metric': int(recent_types.iloc[0])
            })

        # 6. Cluster-based insights
        if clusters:
            high_risk = [c for c in clusters if c['risk_score'] > 60]
            if high_risk:
                insights.append({
                    'type': 'hotspot',
                    'severity': 'danger',
                    'title': 'Active Hotspot Alert',
                    'message': f'{len(high_risk)} high-risk crime hotspots detected. Top cluster has {high_risk[0]["count"]} incidents with risk score {high_risk[0]["risk_score"]}.',
                    'metric': len(high_risk)
                })

        # 7. Weapon trend
        armed = df[df['Weapon Desc'] != 'NONE']
        armed_pct = (len(armed) / len(df) * 100) if len(df) > 0 else 0
        insights.append({
            'type': 'pattern',
            'severity': 'danger' if armed_pct > 20 else 'info',
            'title': 'Armed Crime Rate',
            'message': f'{armed_pct:.1f}% of all crimes involve a weapon. Most common: {armed["Weapon Desc"].mode().iloc[0] if len(armed) > 0 else "N/A"}.',
            'metric': round(armed_pct, 1)
        })

        return insights
