"""
ML Service - Spatial Clustering (DBSCAN, KMeans) and XGBoost Risk Prediction.
Now with joblib model persistence to avoid retraining on every startup.
"""
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN, KMeans
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from scipy.spatial import ConvexHull
import joblib
import logging
import os
from pathlib import Path
from typing import Dict, List, Any, Optional

from services.gis_service import GISService
from config import PREDICTION_SAMPLE_SIZE, RISK_GRID_RESOLUTION, LA_BOUNDS

CLUSTERING_SAMPLE_SIZE = 20000
MODEL_DIR = Path(__file__).resolve().parent.parent.parent / "joblib"
MAPPING_FILE = Path(__file__).resolve().parent.parent.parent / "mapping.json"

logger = logging.getLogger(__name__)


class MLService:
    """Machine Learning service for clustering and risk prediction."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, '_initialized'):
            self._cluster_cache: Dict[str, Any] = {}
            self._risk_grid: Optional[List] = None
            self._rf_model = None
            self._label_encoders: Dict[str, LabelEncoder] = {}
            self._model_metrics: Dict[str, Any] = {}
            self._mapping: Dict = {}
            self._initialized = True
            # Ensure model directory exists
            MODEL_DIR.mkdir(parents=True, exist_ok=True)

    # ─── MODEL PERSISTENCE ───────────────────────────────────────

    def _model_path(self, name: str) -> Path:
        return MODEL_DIR / f"{name}.joblib"

    def _save_model(self, name: str, obj: Any):
        """Save model artifact to disk."""
        path = self._model_path(name)
        joblib.dump(obj, path)
        logger.info(f"Model saved: {path}")

    def _load_model(self, name: str) -> Optional[Any]:
        """Load model artifact from disk if it exists."""
        path = self._model_path(name)
        if path.exists():
            logger.info(f"Loading cached model: {path}")
            return joblib.load(path)
        return None

    def has_cached_models(self) -> bool:
        """Check if all required model caches exist on disk."""
        required = ['rf_risk_model', 'label_encoders', 'model_metrics']
        return all(self._model_path(n).exists() for n in required)

    def load_cached_models(self) -> bool:
        """Attempt to load all models from disk cache. Returns True if successful."""
        try:
            model = self._load_model('rf_risk_model')
            encoders = self._load_model('label_encoders')
            metrics = self._load_model('model_metrics')
            grid = self._load_model('risk_grid')
            
            # Load mapping.json if exists
            import json
            if MAPPING_FILE.exists():
                with open(MAPPING_FILE, 'r') as f:
                    self._mapping = json.load(f)

            if all(x is not None for x in [model, encoders, metrics]):
                self._rf_model = model
                self._label_encoders = encoders
                self._model_metrics = metrics
                if grid is not None:
                    self._risk_grid = grid
                logger.info("All models loaded from disk cache successfully.")
                return True
        except Exception as e:
            logger.warning(f"Failed to load cached models: {e}")
        return False

    # ─── CLUSTERING ───────────────────────────────────────────────

    def run_clustering(
        self, df: pd.DataFrame, algorithm: str = 'dbscan',
        eps: float = 0.01, min_samples: int = 30, n_clusters: int = 15
    ) -> Dict[str, Any]:
        """Run spatial clustering on crime coordinates."""
        cache_key = f"{algorithm}_{eps}_{min_samples}_{n_clusters}"
        if cache_key in self._cluster_cache:
            return self._cluster_cache[cache_key]

        logger.info(f"Running {algorithm} clustering on {len(df)} records...")
        sample_size = min(CLUSTERING_SAMPLE_SIZE, len(df))
        sample = df.sample(n=sample_size, random_state=42)
        coords = sample[['LAT', 'LON']].values

        if algorithm == 'dbscan':
            model = DBSCAN(eps=eps, min_samples=min_samples, metric='euclidean')
            labels = model.fit_predict(coords)
        elif algorithm == 'kmeans':
            model = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
            labels = model.fit_predict(coords)
        else:
            raise ValueError(f"Unknown algorithm: {algorithm}")

        clusters = self._build_cluster_results(coords, labels, sample, df)
        
        # Add police spatial coverage analysis
        try:
            gis_svc = GISService()
            coverage_analysis = gis_svc.analyze_police_coverage(clusters, self._risk_grid)
        except Exception as e:
            logger.error(f"Failed to analyze police coverage: {e}")
            coverage_analysis = {}

        result = {
            'algorithm': algorithm,
            'total_points_sampled': int(sample_size),
            'total_points_dataset': len(df),
            'n_clusters': len(clusters),
            'noise_points_sampled': int((labels == -1).sum()),
            'clusters': clusters,
            'coverage_analysis': coverage_analysis
        }
        self._cluster_cache[cache_key] = result
        logger.info(f"Clustering complete: {len(clusters)} clusters found (stats based on 1M points)")
        return result

    def _build_cluster_results(self, coords, labels, sample_df, full_df) -> List[Dict]:
        """Build structured cluster results with polygons, using full_df for accurate statistics."""
        clusters = []
        unique_labels = sorted(set(labels))
        if -1 in unique_labels:
            unique_labels.remove(-1)

        for label in unique_labels:
            mask = labels == label
            pts = coords[mask]
            
            center_lat = float(pts[:, 0].mean())
            center_lon = float(pts[:, 1].mean())
            
            # Skip clusters with centers outside LA city limits (noise from bad data)
            if not (LA_BOUNDS['lat_min'] <= center_lat <= LA_BOUNDS['lat_max'] and
                    LA_BOUNDS['lon_min'] <= center_lon <= LA_BOUNDS['lon_max']):
                continue
            
            # Find radius from sample to define the cluster area for full data lookup
            # We use a distance-based approach to capture the "hotspot" area
            if len(pts) > 1:
                dist = np.sqrt(np.sum((pts - [center_lat, center_lon])**2, axis=1))
                radius = float(np.percentile(dist, 90)) # 90th percentile distance as radius
                radius = max(radius, 0.005) # Minimum radius (~500m)
            else:
                radius = 0.01 # Default ~1km

            # Query full dataset for points within this cluster's influence
            # Optimization: Use a bounding box filter before distance check
            bbox_mask = (
                (full_df['LAT'] >= center_lat - radius) & (full_df['LAT'] <= center_lat + radius) &
                (full_df['LON'] >= center_lon - radius) & (full_df['LON'] <= center_lon + radius)
            )
            subset_full = full_df[bbox_mask]
            
            # Refine by exact distance
            full_coords = subset_full[['LAT', 'LON']].values
            if len(full_coords) > 0:
                full_dist = np.sqrt(np.sum((full_coords - [center_lat, center_lon])**2, axis=1))
                subset_full = subset_full[full_dist <= radius]
            
            count = len(subset_full)
            if count == 0: continue

            # Severity breakdown from full data
            sev_counts = subset_full['severity'].value_counts().to_dict()

            # Convex hull polygon (still using sample pts for shape efficiency)
            polygon = []
            if len(pts) >= 3:
                try:
                    hull = ConvexHull(pts)
                    hull_pts = pts[hull.vertices]
                    polygon = [[float(p[0]), float(p[1])] for p in hull_pts]
                    polygon.append(polygon[0])
                except Exception:
                    pass

            # Top crime types from full data
            top_crimes = subset_full['Crm Cd Desc'].value_counts().head(5).to_dict()

            # Balanced Risk Score (Relative Severity + Logarithmic Density)
            # This ensures scores are varied and don't saturate at 100 for large datasets.
            violent_count = sev_counts.get('violent', 0)
            property_count = sev_counts.get('property', 0)
            
            # 1. Severity Factor: Importance of violent/property crimes relative to cluster size
            # We give more weight to violence (1.5x) and moderate to property (0.5x)
            severity_ratio = (violent_count * 1.5 + property_count * 0.5) / count if count > 0 else 0
            
            # 2. Density Factor: Importance of volume using a logarithmic scale
            # log10(10000) = 4.0, so a cluster with 10,000 crimes reaches 1.0 density factor
            density_factor = min(np.log10(count + 1) / 4, 1.0)
            
            # Combine: 60% Weight for Severity, 40% for Volume/Density
            risk_score = (severity_ratio * 0.6 + density_factor * 0.4) * 100
            risk_score = round(min(max(risk_score, 0), 100), 1)

            clusters.append({
                'id': int(label),
                'center': [center_lat, center_lon],
                'count': int(count),
                'risk_score': risk_score,
                'severity': {k: int(v) for k, v in sev_counts.items()},
                'top_crimes': {k: int(v) for k, v in top_crimes.items()},
                'polygon': polygon
            })

        clusters.sort(key=lambda c: c['risk_score'], reverse=True)
        return clusters

    # ─── RISK PREDICTION ─────────────────────────────────────────

    def train_risk_model(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Train Random Forest model for crime risk prediction (matching Colab script)."""
        logger.info("Training Random Forest risk prediction model (1M points capacity)...")

        sample_size = min(PREDICTION_SAMPLE_SIZE * 5, len(df)) # Increased sample for RF
        sample = df.sample(n=sample_size, random_state=42).copy()

        # Encoders matching Colab script
        self._label_encoders = {}
        categorical_cols = ['AREA NAME', 'severity', 'Vict Sex', 'Premis Desc']

        for col in categorical_cols:
            le = LabelEncoder()
            sample[col] = sample[col].astype(str).fillna('UNKNOWN')
            sample[col + '_enc'] = le.fit_transform(sample[col])
            self._label_encoders[col] = le

        # Features matching Colab script
        features = [
            'LAT', 'LON', 'hour', 'day_of_week', 'month',
            'AREA NAME_enc', 'is_weekend', 'is_peak_hour',
            'Vict Age', 'Vict Sex_enc', 'Premis Desc_enc'
        ]
        target = 'severity_enc'

        X = sample[features].values
        y = sample[target].values

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.15, random_state=42)

        # Random Forest matching Colab script parameters
        self._rf_model = RandomForestClassifier(
            n_estimators=200,
            max_depth=20,
            min_samples_split=10,
            max_features='sqrt',
            class_weight='balanced',
            n_jobs=-1,
            random_state=42,
            verbose=0
        )
        self._rf_model.fit(X_train, y_train)

        accuracy = float(self._rf_model.score(X_test, y_test))
        self._model_metrics = {
            'accuracy': round(accuracy, 4),
            'features': features,
            'n_samples': len(X_train)
        }
        logger.info(f"RF Model trained. Accuracy: {accuracy:.4f}")

        # Persist to disk
        self._save_model('rf_risk_model', self._rf_model)
        self._save_model('label_encoders', self._label_encoders)
        self._save_model('model_metrics', self._model_metrics)

        return self._model_metrics

    def generate_risk_grid(self, df: pd.DataFrame) -> List[Dict]:
        """Generate a grid-based risk prediction map and persist."""
        if self._risk_grid is not None:
            return self._risk_grid

        logger.info("Generating risk prediction grid...")
        res = RISK_GRID_RESOLUTION

        lat_bins = np.linspace(LA_BOUNDS['lat_min'], LA_BOUNDS['lat_max'], res + 1)
        lon_bins = np.linspace(LA_BOUNDS['lon_min'], LA_BOUNDS['lon_max'], res + 1)

        grid = []
        
        # Prepare features for ML prediction if model is available
        has_model = self._rf_model is not None and all(k in self._label_encoders for k in ['AREA NAME', 'Vict Sex', 'Premis Desc'])
        
        for i in range(res):
            for j in range(res):
                lat_c = (lat_bins[i] + lat_bins[i + 1]) / 2
                lon_c = (lon_bins[j] + lon_bins[j + 1]) / 2

                # Count crimes in cell (Real 1M statistics)
                mask = (
                    (df['LAT'] >= lat_bins[i]) & (df['LAT'] < lat_bins[i + 1]) &
                    (df['LON'] >= lon_bins[j]) & (df['LON'] < lon_bins[j + 1])
                )
                cell_data = df[mask]
                count = len(cell_data)

                if count == 0:
                    continue

                violent_count = (cell_data['severity'] == 'violent').sum()
                
                # Use ML Model to refine risk if available
                # We predict severity for a peak hour at this location
                if has_model:
                    try:
                        # Find nearest Area Name for this cell
                        area_name = cell_data['AREA NAME'].iloc[0] if count > 0 else "Central"
                        area_enc = self._label_encoders['AREA NAME'].transform([area_name])[0]
                        
                        # Use majority/typical values for other features
                        sex_enc = self._label_encoders['Vict Sex'].transform(['M'])[0]
                        premis_name = cell_data['Premis Desc'].mode().iloc[0] if count > 0 else "STREET"
                        premis_enc = self._label_encoders['Premis Desc'].transform([premis_name])[0]
                        
                        # Features: [LAT, LON, hour, day_of_week, month, AREA NAME_enc, is_weekend, is_peak_hour, Vict Age, Vict Sex_enc, Premis Desc_enc]
                        # Predict for 10 PM (High risk hour) on a Friday
                        features = np.array([[
                            lat_c, lon_c, 22, 4, 6, 
                            area_enc, 0, 1, 35, sex_enc, premis_enc
                        ]])
                        probs = self._rf_model.predict_proba(features)[0]
                        
                        # Use the probability of 'violent' (index 2) as part of the score
                        # Classes: 0: Other, 1: Property, 2: Violent
                        ml_risk = probs[2] if len(probs) > 2 else (probs[1] if len(probs) > 1 else 0)
                    except Exception as e:
                        logger.debug(f"Prediction failed for cell: {e}")
                        ml_risk = 0.5
                else:
                    ml_risk = 0.5

                # Composite risk score using 1M statistics + ML Intelligence
                # Scaling density for 1M points (1000 crimes in a cell is now the max density)
                density_score = min(count / 1000, 1.0)
                violent_ratio = violent_count / count if count > 0 else 0
                
                # Final risk: 40% Density, 30% Violent Ratio, 30% ML Predicted Probability
                risk = (density_score * 0.4 + violent_ratio * 0.3 + ml_risk * 0.3) * 100
                risk = round(min(risk, 100), 1)

                grid.append({
                    'lat': round(float(lat_c), 5),
                    'lon': round(float(lon_c), 5),
                    'count': int(count),
                    'violent': int(violent_count),
                    'risk_score': risk,
                    'bounds': [
                        [float(lat_bins[i]), float(lon_bins[j])],
                        [float(lat_bins[i + 1]), float(lon_bins[j + 1])]
                    ]
                })

        grid.sort(key=lambda g: g['risk_score'], reverse=True)
        self._risk_grid = grid

        # Persist to disk
        self._save_model('risk_grid', grid)

        logger.info(f"Risk grid generated: {len(grid)} cells with data")
        return grid

    def get_model_metrics(self) -> Dict[str, float]:
        return self._model_metrics

    def get_mapping(self) -> Dict:
        return getattr(self, '_mapping', {})

    def clear_cache(self):
        """Clear all in-memory and disk caches. Used by /api/retrain."""
        self._cluster_cache.clear()
        self._risk_grid = None
        self._rf_model = None
        self._label_encoders.clear()
        self._model_metrics.clear()
        for f in MODEL_DIR.glob("*.joblib"):
            f.unlink()
        logger.info("All model caches cleared.")