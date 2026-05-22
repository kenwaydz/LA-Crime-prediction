"""
Crime Intelligence GIS Platform - FastAPI Application
Production-grade API with ML, GIS, and Analytics services.
Optimized: model persistence, viewport-based queries, health checks.
"""
import logging
import asyncio
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response

from config import DATA_FILE, API_HOST, API_PORT
from services.data_service import DataService
from services.ml_service import MLService
from services.analytics_service import AnalyticsService
from services.gis_service import GISService

# ─── Logging ──────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(name)s] %(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

# ─── Service Singletons ──────────────────────────────────────────
data_svc = DataService()
ml_svc = MLService()
analytics_svc = AnalyticsService()
gis_svc = GISService()


# ─── Lifespan (startup/shutdown) ─────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load data and train models on startup. Uses cached models if available."""
    logger.info("=" * 60)
    logger.info("CRIME INTELLIGENCE PLATFORM - STARTING")
    logger.info("=" * 60)

    # Load data
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, data_svc.load, DATA_FILE)

    df = data_svc.data

    # Check for cached models first (fast startup)
    if ml_svc.has_cached_models():
        logger.info("Found cached ML models — loading from disk (fast startup)...")
        loaded = await loop.run_in_executor(None, ml_svc.load_cached_models)
        if loaded:
            logger.info("Cached models loaded successfully — skipping training.")
        else:
            logger.warning("Cache load failed — falling back to full training.")
            await _train_all_models(loop, df)
    else:
        logger.info("No cached models found — performing initial training...")
        await _train_all_models(loop, df)

    # Pre-compute analytics
    await loop.run_in_executor(None, analytics_svc.compute_stats, df)
    await loop.run_in_executor(None, gis_svc.generate_heatmap_data, df)

    # Force fresh clustering with latest Gap Analysis algorithm
    ml_svc._cluster_cache.clear()
    await loop.run_in_executor(None, ml_svc.run_clustering, df, 'dbscan')

    logger.info("=" * 60)
    logger.info("ALL SERVICES READY")
    logger.info("=" * 60)

    yield

    logger.info("Shutting down Crime Intelligence Platform...")


async def _train_all_models(loop, df):
    """Run full ML training pipeline."""
    await loop.run_in_executor(None, ml_svc.train_risk_model, df)
    await loop.run_in_executor(None, ml_svc.generate_risk_grid, df)


# ─── FastAPI App ──────────────────────────────────────────────────
app = FastAPI(
    title="Crime Intelligence GIS Platform",
    description="AI-powered geospatial crime analysis system with ML clustering, risk prediction, and real-time analytics.",
    version="2.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ══════════════════════════════════════════════════════════════════
#  API ROUTES
# ══════════════════════════════════════════════════════════════════

@app.get("/")
async def root():
    return {"status": "online", "service": "Crime Intelligence GIS Platform", "version": "2.0.0"}


# ─── Health Check ─────────────────────────────────────────────────

@app.get("/api/health")
async def health_check():
    """Health check endpoint — reports DB, data, and model status."""
    db_ok = False
    try:
        from database import engine
        with engine.connect() as conn:
            conn.execute(engine.dialect.statement_compiler(engine.dialect, None).__class__.__module__ and conn.execute(
                __import__('sqlalchemy').text("SELECT 1")
            ))
            db_ok = True
    except Exception:
        try:
            from database import engine
            from sqlalchemy import text
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                db_ok = True
        except Exception:
            db_ok = False

    return {
        "status": "healthy",
        "database": "connected" if db_ok else "unreachable",
        "data_loaded": data_svc.is_loaded,
        "total_records": len(data_svc.data) if data_svc.is_loaded else 0,
        "models_cached": ml_svc.has_cached_models(),
        "model_metrics": ml_svc.get_model_metrics()
    }


# ─── Crime Data ───────────────────────────────────────────────────

@app.get("/api/crimes")
async def get_crimes(
    crime_type: Optional[str] = None,
    area: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    severity: Optional[str] = None,
    keyword: Optional[str] = None,
    limit: int = Query(default=15000, le=50000),
    offset: int = Query(default=0, ge=0),
    format: str = Query(default="geojson", pattern="^(geojson|json)$")
):
    """Get crime data with filters, returned as GeoJSON or JSON."""
    df, total = data_svc.get_filtered(
        crime_type=crime_type, area=area,
        date_from=date_from, date_to=date_to,
        severity=severity, keyword=keyword,
        limit=limit, offset=offset
    )

    if format == "geojson":
        geojson = gis_svc.to_geojson(df, max_points=len(df))
        return {"total": total, "returned": len(df), "data": geojson}

    records = df[['DR_NO', 'date_str', 'hour', 'AREA NAME', 'Crm Cd Desc',
                   'severity', 'LAT', 'LON', 'Premis Desc', 'Weapon Desc']].to_dict('records')
    return {"total": total, "returned": len(df), "data": records}


# ─── Viewport-Based Crimes (Scalable) ────────────────────────────

@app.get("/api/viewport-crimes")
async def get_viewport_crimes(
    south: float = Query(...),
    north: float = Query(...),
    west: float = Query(...),
    east: float = Query(...),
    limit: int = Query(default=20000, le=50000)
):
    """Get crimes only within the visible map viewport.
    This replaces sending 3000+ markers at once."""
    bounds = {'south': south, 'north': north, 'west': west, 'east': east}
    result = gis_svc.to_geojson_viewport(data_svc.data, bounds, max_points=limit)
    return result


@app.get("/api/crime-types")
async def get_crime_types():
    return {"crime_types": data_svc.get_crime_types()}


@app.get("/api/areas")
async def get_areas():
    return {"areas": data_svc.get_areas()}

@app.get("/api/mapping")
async def get_mapping():
    """Get the loaded category mappings from mapping.json."""
    return ml_svc.get_mapping()


@app.get("/api/date-range")
async def get_date_range():
    return data_svc.get_date_range()


# ─── Hotspots / Clustering ────────────────────────────────────────

@app.get("/api/hotspots")
async def get_hotspots(
    algorithm: str = Query(default="dbscan", pattern="^(dbscan|kmeans)$"),
    eps: float = Query(default=0.01, gt=0),
    min_samples: int = Query(default=30, gt=0),
    n_clusters: int = Query(default=15, gt=1)
):
    """Get spatial clustering results (hotspot polygons)."""
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        None, ml_svc.run_clustering, data_svc.data,
        algorithm, eps, min_samples, n_clusters
    )
    return result


# ─── Police Coverage Analysis ─────────────────────────────────────

@app.get("/api/police-stations")
async def get_police_stations():
    """Get all police stations from OSM within the dataset bounding box."""
    loop = asyncio.get_event_loop()
    stations = await loop.run_in_executor(None, gis_svc.get_police_stations)
    return {"total": len(stations), "stations": stations}


@app.get("/api/police-coverage")
async def get_police_coverage(
    algorithm: str = Query(default="dbscan", pattern="^(dbscan|kmeans)$"),
    threshold_km: float = Query(default=3.0, gt=0),
):
    """Analyze police spatial coverage relative to crime hotspots.
    Returns existing stations, enriched clusters with distance info,
    and proposed new station locations for uncovered high-risk zones."""
    loop = asyncio.get_event_loop()
    # Get clusters first
    clusters_result = await loop.run_in_executor(
        None, ml_svc.run_clustering, data_svc.data, algorithm
    )
    return clusters_result


# ─── Risk Map ─────────────────────────────────────────────────────

@app.get("/api/risk-map")
async def get_risk_map():
    """Get predicted risk grid for the map."""
    grid = ml_svc.generate_risk_grid(data_svc.data)
    metrics = ml_svc.get_model_metrics()
    return {"model_metrics": metrics, "grid_cells": len(grid), "grid": grid}


# ─── Heatmap ──────────────────────────────────────────────────────

@app.get("/api/heatmap")
async def get_heatmap(sample_size: int = Query(default=100000, le=200000)):
    """Get heatmap data points [lat, lon, intensity]."""
    points = gis_svc.generate_heatmap_data(data_svc.data, sample_size=sample_size)
    return {"total_points": len(points), "points": points}


# ─── Statistics ───────────────────────────────────────────────────

@app.get("/api/stats")
async def get_stats():
    """Get comprehensive crime statistics."""
    return analytics_svc.compute_stats(data_svc.data)


# ─── Temporal Analysis ────────────────────────────────────────────

@app.get("/api/temporal")
async def get_temporal():
    """Get temporal crime patterns (hourly, daily, monthly)."""
    return analytics_svc.compute_temporal(data_svc.data)


# ─── Timeline ─────────────────────────────────────────────────────

@app.get("/api/timeline")
async def get_timeline(
    granularity: str = Query(default="monthly", pattern="^(daily|weekly|monthly)$")
):
    """Get crime evolution timeline for animation."""
    return {"granularity": granularity, "data": analytics_svc.compute_timeline(data_svc.data, granularity)}


# ─── Time Slices (for map animation) ─────────────────────────────

@app.get("/api/time-slices")
async def get_time_slices():
    """Get time-sliced crime data for map animation."""
    loop = asyncio.get_event_loop()
    slices = await loop.run_in_executor(None, gis_svc.get_time_slices, data_svc.data)
    return {"total_periods": len(slices), "slices": slices}


# ─── AI Insights ──────────────────────────────────────────────────

@app.get("/api/insights")
async def get_insights():
    """Get AI-generated analytical insights."""
    clusters = ml_svc.run_clustering(data_svc.data)
    insights = analytics_svc.generate_insights(data_svc.data, clusters.get('clusters', []))
    return {"insights": insights}


# ─── Export ───────────────────────────────────────────────────────

@app.get("/api/export/geojson")
async def export_geojson(
    crime_type: Optional[str] = None,
    area: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    limit: int = Query(default=5000, le=50000)
):
    """Export filtered data as GeoJSON."""
    df, _ = data_svc.get_filtered(crime_type=crime_type, area=area,
                                   date_from=date_from, date_to=date_to, limit=limit)
    geojson = gis_svc.export_geojson(df)
    return PlainTextResponse(content=geojson, media_type="application/geo+json",
                            headers={"Content-Disposition": "attachment; filename=crimes.geojson"})


@app.get("/api/export/csv")
async def export_csv(
    crime_type: Optional[str] = None,
    area: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    limit: int = Query(default=10000, le=100000)
):
    """Export filtered data as CSV."""
    df, _ = data_svc.get_filtered(crime_type=crime_type, area=area,
                                   date_from=date_from, date_to=date_to, limit=limit)
    csv_str = gis_svc.export_csv(df)
    return PlainTextResponse(content=csv_str, media_type="text/csv",
                            headers={"Content-Disposition": "attachment; filename=crimes.csv"})


# ─── Search ───────────────────────────────────────────────────────

@app.get("/api/search")
async def search_crimes(
    q: str = Query(..., min_length=2),
    limit: int = Query(default=100, le=1000)
):
    """Smart search across crime data."""
    df, total = data_svc.get_filtered(keyword=q, limit=limit)
    geojson = gis_svc.to_geojson(df, max_points=len(df))
    return {"query": q, "total": total, "returned": len(df), "data": geojson}


# ─── Geo-fence Alerts ─────────────────────────────────────────────

@app.get("/api/alerts")
async def get_alerts(threshold: float = Query(default=60.0, ge=0, le=100)):
    """Get geo-fencing alerts for high-risk zones."""
    grid = ml_svc.generate_risk_grid(data_svc.data)
    alerts = [cell for cell in grid if cell['risk_score'] >= threshold]
    return {
        "threshold": threshold,
        "total_alerts": len(alerts),
        "alerts": alerts[:50]
    }


# ─── Retrain Models ──────────────────────────────────────────────

@app.post("/api/retrain")
async def retrain_models():
    """Force retrain all ML models and regenerate caches."""
    loop = asyncio.get_event_loop()
    ml_svc.clear_cache()
    df = data_svc.data
    await loop.run_in_executor(None, ml_svc.train_risk_model, df)
    await loop.run_in_executor(None, ml_svc.generate_risk_grid, df)
    await loop.run_in_executor(None, ml_svc.run_clustering, df, 'dbscan')
    return {
        "status": "retrained",
        "metrics": ml_svc.get_model_metrics(),
        "risk_grid_cells": len(ml_svc.generate_risk_grid(df))
    }


# ─── Vector Tiles (PostGIS MVT) — Render 1M+ points ─────────────

@app.get("/api/tiles/{z}/{x}/{y}.pbf")
async def get_vector_tile(z: int, x: int, y: int):
    """Generate Mapbox Vector Tiles from PostGIS for rendering millions of points.
    Uses ST_AsMVT for binary tile encoding — the industry standard for massive datasets."""
    import math
    from database import engine
    from sqlalchemy import text
    from config import TABLE_NAME

    # Convert tile coordinates to lat/lon bounding box
    n = 2.0 ** z
    lon_min = x / n * 360.0 - 180.0
    lat_max = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    lon_max = (x + 1) / n * 360.0 - 180.0
    lat_min = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n))))

    query = text(f"""
        WITH
        bounds AS (
            SELECT ST_Transform(
                ST_MakeEnvelope(:lon_min, :lat_min, :lon_max, :lat_max, 4326),
                3857
            ) AS geom
        ),
        mvtgeom AS (
            SELECT
                ST_AsMVTGeom(
                    ST_Transform(t.geom, 3857),
                    bounds.geom,
                    4096, 256, true
                ) AS geom,
                CASE
                    WHEN UPPER(t."Crm Cd Desc") SIMILAR TO
                        '%%(ASSAULT|ROBBERY|HOMICIDE|RAPE|KIDNAPPING|SHOOTING|BATTERY)%%'
                        THEN 'v'
                    WHEN UPPER(t."Crm Cd Desc") SIMILAR TO
                        '%%(THEFT|BURGLARY|STOLEN|VANDALISM|SHOPLIFTING)%%'
                        THEN 'p'
                    ELSE 'o'
                END AS s
            FROM "{TABLE_NAME}" t, bounds
            WHERE t.geom && ST_Transform(bounds.geom, 4326)
              AND ST_Intersects(t.geom, ST_Transform(bounds.geom, 4326))
        )
        SELECT ST_AsMVT(mvtgeom.*, 'crimes', 4096, 'geom') AS tile
        FROM mvtgeom
    """)

    try:
        loop = asyncio.get_event_loop()
        def _run_tile_query():
            with engine.connect() as conn:
                result = conn.execute(query, {
                    'lon_min': lon_min, 'lat_min': lat_min,
                    'lon_max': lon_max, 'lat_max': lat_max
                })
                row = result.fetchone()
                return bytes(row[0]) if row and row[0] else b''

        tile_bytes = await loop.run_in_executor(None, _run_tile_query)

        return Response(
            content=tile_bytes,
            media_type="application/vnd.mapbox-vector-tile",
            headers={
                "Cache-Control": "public, max-age=3600",
                "Access-Control-Allow-Origin": "*"
            }
        )
    except Exception as e:
        logger.error(f"Vector tile error: {e}")
        return Response(content=b'', media_type="application/vnd.mapbox-vector-tile")


# ─── Compact All Points (fallback for non-PostGIS) ───────────────

@app.get("/api/all-points")
async def get_all_points():
    """Return ALL crime points in a compact [lat, lon, severity_code] format.
    severity_code: 0=violent, 1=property, 2=other
    Used as fallback when PostGIS MVT tiles are not available."""
    df = data_svc.data
    severity_map = {'violent': 0, 'property': 1, 'other': 2}
    codes = df['severity'].map(severity_map).fillna(2).astype(int).values
    lats = df['LAT'].round(5).values
    lons = df['LON'].round(5).values

    # Return as compact arrays (much smaller than GeoJSON)
    return {
        "total": len(df),
        "lats": lats.tolist(),
        "lons": lons.tolist(),
        "severity": codes.tolist()
    }


# ══════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=API_HOST, port=API_PORT, reload=True, log_level="info")

