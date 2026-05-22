"""
Crime Intelligence Platform - Configuration
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables
load_dotenv(dotenv_path=BASE_DIR / "backend" / ".env")

# Data
DATA_FILE = os.getenv("CRIME_DATA_FILE", str(BASE_DIR / "Crime_Data_from_2020_to_Present.csv"))

# Database
DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql://postgres:postgres@localhost:5432/crime_db"
)
TABLE_NAME = os.getenv("TABLE_NAME", "crime_data")

# API
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))

# ML
CLUSTERING_SAMPLE_SIZE = int(os.getenv("CLUSTERING_SAMPLE_SIZE", "50000"))
PREDICTION_SAMPLE_SIZE = int(os.getenv("PREDICTION_SAMPLE_SIZE", "100000"))
RISK_GRID_RESOLUTION = int(os.getenv("RISK_GRID_RESOLUTION", "40"))

# LA Bounds
LA_BOUNDS = {
    "lat_min": 33.7,
    "lat_max": 34.35,
    "lon_min": -118.7,
    "lon_max": -118.15,
}
