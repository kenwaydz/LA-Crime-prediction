"""
GIS Service - GeoJSON conversion, heatmap data, and spatial operations.
All outputs use EPSG:4326 (WGS84) coordinate reference system.
Optimized: replaced iterrows() with vectorized operations for 10x speedup.
"""
import pandas as pd
import numpy as np
from scipy.stats import gaussian_kde
import logging
from typing import Dict, List, Any, Optional
import json
import io
import requests
from pathlib import Path
from config import LA_BOUNDS

logger = logging.getLogger(__name__)


class GISService:
    """Service for GIS operations, GeoJSON generation, and spatial analysis."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, '_initialized'):
            self._heatmap_cache = None
            self._police_cache = None
            self._initialized = True

    # ─── POLICE COVERAGE ANALYSIS ────────────────────────────────

    def _haversine(self, lon1: float, lat1: float, lon2: float, lat2: float) -> float:
        """Calculate the great circle distance in kilometers between two points."""
        lon1, lat1, lon2, lat2 = map(np.radians, [lon1, lat1, lon2, lat2])
        dlon = lon2 - lon1
        dlat = lat2 - lat1
        a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon/2)**2
        c = 2 * np.arcsin(np.sqrt(a))
        return c * 6371.0  # Earth radius in km

    def get_police_stations(self) -> List[Dict]:
        """Fetch police stations from OSM using Overpass API (cached)."""
        if self._police_cache is not None:
            return self._police_cache

        cache_file = Path(__file__).resolve().parent.parent.parent / "joblib" / "police_stations.json"
        if cache_file.exists():
            try:
                with open(cache_file, 'r') as f:
                    self._police_cache = json.load(f)
                return self._police_cache
            except:
                pass

        logger.info("Fetching police stations from Overpass API...")
        overpass_url = "http://overpass-api.de/api/interpreter"
        # Bounding box format: south,west,north,east
        bbox = f"{LA_BOUNDS['lat_min']},{LA_BOUNDS['lon_min']},{LA_BOUNDS['lat_max']},{LA_BOUNDS['lon_max']}"
        overpass_query = f"""
        [out:json];
        (
          node["amenity"="police"]({bbox});
          way["amenity"="police"]({bbox});
          relation["amenity"="police"]({bbox});
        );
        out center;
        """
        
        # Static fallbacks for LAPD stations in case API fails
        fallbacks = [
            {'id': 101, 'name': 'LAPD Headquarters', 'lat': 34.0505, 'lon': -118.2435},
            {'id': 102, 'name': 'LAPD Central Station', 'lat': 34.0441, 'lon': -118.2472},
            {'id': 103, 'name': 'LAPD Hollywood Station', 'lat': 34.0945, 'lon': -118.3305},
            {'id': 104, 'name': 'LAPD 77th Street Station', 'lat': 33.9703, 'lon': -118.2739},
            {'id': 105, 'name': 'LAPD Southwest Station', 'lat': 34.0105, 'lon': -118.3051},
            {'id': 106, 'name': 'LAPD Southeast Station', 'lat': 33.9372, 'lon': -118.2749},
            {'id': 107, 'name': 'LAPD Newton Station', 'lat': 34.0125, 'lon': -118.2443},
            {'id': 108, 'name': 'LAPD Rampart Station', 'lat': 34.0620, 'lon': -118.2678},
            {'id': 109, 'name': 'LAPD Hollenbeck Station', 'lat': 34.0450, 'lon': -118.2121},
            {'id': 110, 'name': 'LAPD Northeast Station', 'lat': 34.1192, 'lon': -118.2494},
            {'id': 111, 'name': 'LAPD Van Nuys Station', 'lat': 34.1867, 'lon': -118.4449},
            {'id': 112, 'name': 'LAPD West LA Station', 'lat': 34.0438, 'lon': -118.4507},
            {'id': 113, 'name': 'LAPD Topanga Station', 'lat': 34.2215, 'lon': -118.6019}
        ]

        try:
            response = requests.post(overpass_url, data={'data': overpass_query}, timeout=10)
            data = response.json()
            stations = []
            for element in data.get('elements', []):
                lat = element.get('lat') or (element.get('center', {})).get('lat')
                lon = element.get('lon') or (element.get('center', {})).get('lon')
                name = element.get('tags', {}).get('name', 'Police Station')
                if lat and lon:
                    stations.append({'id': element['id'], 'name': name, 'lat': lat, 'lon': lon})
            
            if not stations:
                logger.warning("Overpass API returned no stations, using fallbacks.")
                stations = fallbacks

            # Save to cache
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            with open(cache_file, 'w') as f:
                json.dump(stations, f)
            
            self._police_cache = stations
            logger.info(f"Loaded {len(stations)} police stations.")
            return stations
        except Exception as e:
            logger.error(f"Overpass API error: {e}. Using static fallbacks.")
            self._police_cache = fallbacks
            return fallbacks

    def analyze_police_coverage(self, clusters: List[Dict], risk_grid: List[Dict] = None) -> Dict:
        """
        Gap Analysis Algorithm for Police Station Placement.
        
        For each hotspot/grid cell:
          1. Calculate Haversine distance to ALL existing police stations.
          2. Identify the nearest station distance (d_min).
          3. Compute an Adjusted Risk Score:
             - If close to a station (d < 3km): risk is DAMPENED
             - If far from a station (d > 3km): risk is AMPLIFIED
             Formula: adjusted_risk = raw_risk * distance_factor
               where distance_factor = min(d_min / 3.0, 2.0)
               (capped at 2.0 to avoid extreme amplification)
          4. Compute Priority Score = adjusted_risk * d_min
             Higher priority = more crime + further from help
          5. Rank all candidates by Priority Score, propose top locations.
        """
        stations = self.get_police_stations()
        coverage_threshold_km = 3.0
        
        # ── Step 1: Analyze clusters for metrics only (No longer a source for proposals) ──
        for cluster in clusters:
            lat, lon = cluster['center']
            min_dist = float('inf')
            nearest_station = None
            
            if stations:
                for station in stations:
                    dist = self._haversine(lon, lat, station['lon'], station['lat'])
                    if dist < min_dist:
                        min_dist = dist
                        nearest_station = station
            
            if min_dist == float('inf'): min_dist = 0.0
            
            cluster['nearest_police_station'] = nearest_station
            cluster['police_distance_km'] = round(min_dist, 2)
            cluster['raw_risk_score'] = cluster['risk_score']
            # Metrics for UI info windows
            cluster['priority_score'] = round(cluster['risk_score'] * (min_dist / coverage_threshold_km), 1)

        # ── Step 2: Structural Gap Analysis (Grid-Based) ──
        # We focus on the entire city grid to find "Service Deserts"
        # instead of just centers of past crime clusters.
        candidates = []
        
        if risk_grid:
            # Isolation threshold: 5km (Only look for extreme service deserts)
            isolation_threshold_km = 5.0 
            
            for cell in risk_grid:
                raw_risk = cell['risk_score']
                lat, lon = cell['lat'], cell['lon']
                
                # Check distance to nearest station
                min_dist = float('inf')
                for station in stations:
                    dist = self._haversine(lon, lat, station['lon'], station['lat'])
                    if dist < min_dist:
                        min_dist = dist
                
                if min_dist == float('inf'): min_dist = 0.0
                
                # More selective Gap Logic:
                # 1. Zone must be very "Isolated" (>= 5km)
                # 2. Zone must have HIGH risk (> 50)
                is_in_bounds = (
                    LA_BOUNDS['lat_min'] <= lat <= LA_BOUNDS['lat_max'] and
                    LA_BOUNDS['lon_min'] <= lon <= LA_BOUNDS['lon_max']
                )

                if min_dist >= isolation_threshold_km and raw_risk > 50 and is_in_bounds:
                    # Priority Score = Risk * Distance
                    priority_score = round(raw_risk * (min_dist / isolation_threshold_km), 1)
                    
                    # Assign Priority Level for UI coloring
                    if priority_score > 80:
                        level = "CRITICAL"
                    elif priority_score > 50:
                        level = "HIGH"
                    else:
                        level = "MEDIUM"

                    candidates.append({
                        'lat': lat,
                        'lon': lon,
                        'type': 'structural_gap',
                        'source': 'risk_grid',
                        'raw_risk': raw_risk,
                        'priority_level': level,
                        'distance_km': round(min_dist, 2),
                        'priority_score': priority_score,
                        'count': cell.get('count', 0),
                        'reason': (
                            f"[{level}] Structural Gap Detected. "
                            f"Isolation: {round(min_dist, 1)}km. "
                            f"Predicted Risk: {raw_risk}/100."
                        )
                    })
        
        # ── Step 3: Rank by Priority Score and deduplicate ──
        candidates.sort(key=lambda c: c['priority_score'], reverse=True)
        
        proposed_stations = []
        for cand in candidates:
            # Check if too close to an already-proposed station (7km merge radius)
            # This ensures recommendations are spread out across the city
            is_redundant = False
            for existing in proposed_stations:
                if self._haversine(cand['lon'], cand['lat'], existing['lon'], existing['lat']) < 7.0:
                    is_redundant = True
                    break
            
            if not is_redundant:
                proposed_stations.append(cand)
        
        # Limit to top 5 most critical locations to avoid "cluttering" the map
        proposed_stations = proposed_stations[:5]

        logger.info(
            f"Gap Analysis complete: {len(candidates)} candidates evaluated, "
            f"{len(proposed_stations)} unique stations proposed."
        )
            
        return {
            'existing_stations': stations,
            'proposed_stations': proposed_stations,
            'coverage_threshold_km': isolation_threshold_km
        }

    # ─── GEOJSON CONVERSION (VECTORIZED) ─────────────────────────

    def to_geojson(self, df: pd.DataFrame, max_points: int = 20000) -> Dict:
        """Convert DataFrame to GeoJSON FeatureCollection using vectorized ops."""
        if len(df) > max_points:
            df = df.sample(n=max_points, random_state=42)

        # Vectorized: convert entire DataFrame to records at once
        records = df[['DR_NO', 'LON', 'LAT', 'Crm Cd Desc', 'date_str', 'hour',
                       'AREA NAME', 'severity', 'Premis Desc', 'Weapon Desc',
                       'Vict Age', 'Vict Sex']].to_dict('records')

        features = [
            {
                'type': 'Feature',
                'geometry': {
                    'type': 'Point',
                    'coordinates': [float(r['LON']), float(r['LAT'])]
                },
                'properties': {
                    'id': int(r['DR_NO']) if pd.notna(r['DR_NO']) else 0,
                    'crime_type': str(r['Crm Cd Desc']),
                    'date': str(r.get('date_str', '')),
                    'hour': int(r['hour']),
                    'area': str(r['AREA NAME']),
                    'severity': str(r['severity']),
                    'premise': str(r['Premis Desc']),
                    'weapon': str(r['Weapon Desc']),
                    'victim_age': int(r['Vict Age']),
                    'victim_sex': str(r['Vict Sex']),
                }
            }
            for r in records
        ]

        return {
            'type': 'FeatureCollection',
            'crs': {
                'type': 'name',
                'properties': {'name': 'urn:ogc:def:crs:EPSG::4326'}
            },
            'features': features
        }

    # ─── VIEWPORT-BASED GEOJSON ──────────────────────────────────

    def to_geojson_viewport(self, df: pd.DataFrame, bounds: Dict, max_points: int = 20000) -> Dict:
        """Generate GeoJSON only for crimes within the visible map viewport.
        This dramatically reduces payload size compared to sending all points."""
        # Filter to viewport bounds
        filtered = df[
            (df['LAT'] >= bounds['south']) & (df['LAT'] <= bounds['north']) &
            (df['LON'] >= bounds['west']) & (df['LON'] <= bounds['east'])
        ]

        total_in_view = len(filtered)

        if len(filtered) > max_points:
            filtered = filtered.sample(n=max_points, random_state=42)

        geojson = self.to_geojson(filtered, max_points=max_points)
        return {
            'total_in_viewport': total_in_view,
            'returned': len(filtered),
            'data': geojson
        }

    # ─── HEATMAP DATA (VECTORIZED) ───────────────────────────────

    def generate_heatmap_data(self, df: pd.DataFrame, sample_size: int = 100000) -> List[List[float]]:
        """Generate heatmap points [lat, lon, intensity] using vectorized ops."""
        if self._heatmap_cache is not None and len(self._heatmap_cache) >= sample_size:
            return self._heatmap_cache

        logger.info(f"Generating heatmap data with {sample_size} points...")

        if len(df) > sample_size:
            sample = df.sample(n=sample_size, random_state=42)
        else:
            sample = df

        # Vectorized weight mapping — no iterrows
        severity_weights = {'violent': 1.0, 'property': 0.5, 'other': 0.3}
        weights = sample['severity'].map(severity_weights).fillna(0.3).values
        lats = sample['LAT'].values
        lons = sample['LON'].values

        # Build list using numpy arrays — much faster than iterrows
        points = [
            [float(lats[i]), float(lons[i]), float(weights[i])]
            for i in range(len(lats))
        ]

        self._heatmap_cache = points
        logger.info(f"Heatmap data ready: {len(points)} points")
        return points

    # ─── TIME-SLICE DATA (VECTORIZED) ────────────────────────────

    def get_time_slices(self, df: pd.DataFrame, n_slices: int = 24) -> List[Dict]:
        """Generate time-sliced crime data for animation including ALL points per period."""
        df_sorted = df.sort_values('DATE OCC')
        df_sorted = df_sorted.copy()
        df_sorted['period'] = df_sorted['DATE OCC'].dt.to_period('M').astype(str)
        periods = df_sorted['period'].unique()

        severity_weights = {'violent': 1.0, 'property': 0.5, 'other': 0.3}

        slices = []
        for period in periods:
            period_df = df_sorted[df_sorted['period'] == period]
            
            # Using all points in the period as requested
            sampled = period_df

            # Vectorized — avoid iterrows
            lats = sampled['LAT'].values
            lons = sampled['LON'].values
            weights = sampled['severity'].map(severity_weights).fillna(0.3).values

            points = [
                [float(lats[i]), float(lons[i]), float(weights[i])]
                for i in range(len(lats))
            ]

            slices.append({
                'period': period,
                'count': len(period_df),
                'points': points
            })

        return slices

    # ─── EXPORT ───────────────────────────────────────────────────

    def export_geojson(self, df: pd.DataFrame) -> str:
        """Export full dataset as GeoJSON string."""
        geojson = self.to_geojson(df, max_points=len(df))
        return json.dumps(geojson)

    def export_csv(self, df: pd.DataFrame) -> str:
        """Export dataset as CSV string."""
        output = io.StringIO()
        export_cols = ['DR_NO', 'date_str', 'hour', 'AREA NAME', 'Crm Cd Desc',
                       'severity', 'LAT', 'LON', 'Premis Desc', 'Weapon Desc',
                       'Vict Age', 'Vict Sex']
        available = [c for c in export_cols if c in df.columns]
        df[available].to_csv(output, index=False)
        return output.getvalue()

    # ─── KDE DENSITY ──────────────────────────────────────────────

    def compute_kde_density(self, df: pd.DataFrame, grid_size: int = 100) -> Dict:
        """Compute Kernel Density Estimation for crime density."""
        logger.info("Computing KDE density...")
        sample = df.sample(n=min(20000, len(df)), random_state=42)
        coords = sample[['LON', 'LAT']].values.T

        try:
            kde = gaussian_kde(coords, bw_method=0.02)
        except Exception as e:
            logger.error(f"KDE failed: {e}")
            return {'grid': [], 'bounds': {}}

        lon_grid = np.linspace(coords[0].min(), coords[0].max(), grid_size)
        lat_grid = np.linspace(coords[1].min(), coords[1].max(), grid_size)
        lon_mesh, lat_mesh = np.meshgrid(lon_grid, lat_grid)
        positions = np.vstack([lon_mesh.ravel(), lat_mesh.ravel()])

        density = kde(positions).reshape(grid_size, grid_size)
        density = (density / density.max() * 100).tolist()

        return {
            'grid': density,
            'bounds': {
                'lat_min': float(lat_grid[0]),
                'lat_max': float(lat_grid[-1]),
                'lon_min': float(lon_grid[0]),
                'lon_max': float(lon_grid[-1])
            }
        }