"""
Crime Data Service - Loading, preprocessing, and caching of LAPD crime data.
Singleton pattern ensures data is loaded once and shared across the application.
"""
import pandas as pd
import numpy as np
import logging
from typing import Optional, Dict, List, Tuple

logger = logging.getLogger(__name__)


class DataService:
    """Singleton service for crime data loading and preprocessing."""

    _instance = None
    _data: Optional[pd.DataFrame] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @property
    def data(self) -> pd.DataFrame:
        if self._data is None:
            raise RuntimeError("Data not loaded. Call load() first.")
        return self._data

    @property
    def is_loaded(self) -> bool:
        return self._data is not None

    def load(self, filepath: str) -> pd.DataFrame:
        """Load and preprocess the crime data from PostgreSQL."""
        if self.is_loaded:
            logger.info("Data already loaded, returning cached version.")
            return self._data

        from database import engine
        from sqlalchemy import text
        from config import TABLE_NAME

        logger.info(f"Loading crime data from PostgreSQL table: {TABLE_NAME}...")

        try:
            # Query the database - The table already has LAT/LON from CSV
            # We exclude 'geom' to avoid duplicate columns and binary type issues in pandas
            query = f'SELECT "DR_NO", "DATE OCC", "TIME OCC", "AREA", "AREA NAME", "Crm Cd Desc", "Vict Age", "Vict Sex", "Premis Desc", "Weapon Used Cd", "Weapon Desc", "Status Desc", "LAT", "LON", "LOCATION" FROM "{TABLE_NAME}"'
            df = pd.read_sql(query, engine)
            logger.info(f"Data loaded from DB: {len(df)} rows")
            logger.info(f"Columns found in DB: {df.columns.tolist()}")

            # Rename columns to uppercase to match existing logic
            df.columns = [c.upper() for c in df.columns]

            # Map snake_case or SPACE CASE to the internal "Cased Space" format
            mapping = {
                'DATE_OCC': 'DATE OCC',
                'DATE OCC': 'DATE OCC',
                'TIME_OCC': 'TIME OCC',
                'TIME OCC': 'TIME OCC',
                'AREA_NAME': 'AREA NAME',
                'AREA NAME': 'AREA NAME',
                'CRM_CD_DESC': 'Crm Cd Desc',
                'CRM CD DESC': 'Crm Cd Desc',
                'VICT_AGE': 'Vict Age',
                'VICT AGE': 'Vict Age',
                'VICT_SEX': 'Vict Sex',
                'VICT SEX': 'Vict Sex',
                'PREMIS_DESC': 'Premis Desc',
                'PREMIS DESC': 'Premis Desc',
                'WEAPON_USED_CD': 'Weapon Used Cd',
                'WEAPON USED CD': 'Weapon Used Cd',
                'WEAPON_DESC': 'Weapon Desc',
                'WEAPON DESC': 'Weapon Desc',
                'STATUS_DESC': 'Status Desc',
                'STATUS DESC': 'Status Desc'
            }
            df = df.rename(columns=mapping)
            
            # Ensure critical columns are present
            if 'LAT' not in df.columns or 'LON' not in df.columns:
                logger.warning("LAT/LON columns not found. Check your database schema.")
        except Exception as e:
            logger.error(f"Failed to load data from database: {e}")
            logger.info("Falling back to CSV loading...")
            usecols = [
                'DR_NO', 'DATE OCC', 'TIME OCC', 'AREA', 'AREA NAME',
                'Crm Cd Desc', 'Vict Age', 'Vict Sex', 'Premis Desc',
                'Weapon Used Cd', 'Weapon Desc', 'Status Desc',
                'LAT', 'LON', 'LOCATION'
            ]
            df = pd.read_csv(filepath, usecols=usecols, low_memory=False)
            logger.info(f"CSV data loaded as fallback: {len(df)} rows")

        # --- Coordinate cleaning ---
        df = df[(df['LAT'] != 0) & (df['LON'] != 0)]
        df = df.dropna(subset=['LAT', 'LON', 'DATE OCC'])

        # Filter to LA bounding box
        df = df[
            (df['LAT'] >= 33.7) & (df['LAT'] <= 34.35) &
            (df['LON'] >= -118.7) & (df['LON'] <= -118.15)
        ]

        # --- Date parsing ---
        df['DATE OCC'] = pd.to_datetime(df['DATE OCC'], format='mixed', errors='coerce')
        df = df.dropna(subset=['DATE OCC'])

        # --- Temporal features ---
        df['hour'] = (df['TIME OCC'] // 100).clip(0, 23).astype(int)
        df['day_of_week'] = df['DATE OCC'].dt.dayofweek
        df['month'] = df['DATE OCC'].dt.month
        df['year'] = df['DATE OCC'].dt.year
        df['date_str'] = df['DATE OCC'].dt.strftime('%Y-%m-%d')
        
        # New ML features for 1M Random Forest model
        df['is_weekend'] = (df['day_of_week'] >= 5).astype(int)
        df['is_peak_hour'] = df['hour'].isin([18, 19, 20, 21, 22, 23, 0, 1]).astype(int)

        # --- Text field cleaning ---
        df['Crm Cd Desc'] = df['Crm Cd Desc'].fillna('UNKNOWN').str.strip()
        df['AREA NAME'] = df['AREA NAME'].fillna('UNKNOWN').str.strip()
        df['Premis Desc'] = df['Premis Desc'].fillna('UNKNOWN').str.strip()
        df['Weapon Desc'] = df['Weapon Desc'].fillna('NONE')
        df['Vict Sex'] = df['Vict Sex'].fillna('X')
        df['Vict Age'] = pd.to_numeric(df['Vict Age'], errors='coerce').fillna(0).astype(int)

        # --- Crime severity classification ---
        violent = ['ASSAULT', 'ROBBERY', 'HOMICIDE', 'RAPE', 'KIDNAPPING', 'SHOOTING', 'BATTERY']
        property_kw = ['THEFT', 'BURGLARY', 'STOLEN', 'VANDALISM', 'SHOPLIFTING']

        def classify(desc):
            d = str(desc).upper()
            if any(k in d for k in violent):
                return 'violent'
            if any(k in d for k in property_kw):
                return 'property'
            return 'other'

        df['severity'] = df['Crm Cd Desc'].apply(classify)

        df = df.sort_values('DATE OCC').reset_index(drop=True)

        self._data = df
        logger.info(f"Preprocessed data ready: {len(df)} rows")
        return df

    def get_filtered(
        self,
        crime_type: Optional[str] = None,
        area: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        severity: Optional[str] = None,
        keyword: Optional[str] = None,
        limit: int = 5000,
        offset: int = 0
    ) -> Tuple[pd.DataFrame, int]:
        """Return filtered crime data with pagination."""
        df = self.data

        if crime_type:
            import re
            df = df[df['Crm Cd Desc'].str.contains(re.escape(crime_type), case=False, na=False)]
        if area:
            import re
            df = df[df['AREA NAME'].str.contains(re.escape(area), case=False, na=False)]
        if date_from:
            df = df[df['DATE OCC'] >= pd.to_datetime(date_from)]
        if date_to:
            df = df[df['DATE OCC'] <= pd.to_datetime(date_to)]
        if severity:
            df = df[df['severity'] == severity]
        if keyword:
            import re
            escaped_kw = re.escape(keyword)
            mask = (
                df['Crm Cd Desc'].str.contains(escaped_kw, case=False, na=False) |
                df['AREA NAME'].str.contains(escaped_kw, case=False, na=False) |
                df['Premis Desc'].str.contains(escaped_kw, case=False, na=False) |
                df['LOCATION'].str.contains(escaped_kw, case=False, na=False)
            )
            df = df[mask]

        total = len(df)
        df = df.iloc[offset:offset + limit]
        return df, total

    def get_crime_types(self) -> List[str]:
        return sorted(self.data['Crm Cd Desc'].unique().tolist())

    def get_areas(self) -> List[str]:
        return sorted(self.data['AREA NAME'].unique().tolist())

    def get_date_range(self) -> Dict[str, str]:
        return {
            'min': str(self.data['DATE OCC'].min().date()),
            'max': str(self.data['DATE OCC'].max().date())
        }
