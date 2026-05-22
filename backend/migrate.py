import os
import pandas as pd
import logging
from sqlalchemy import text
from database import engine, Base
from models import Crime
from config import DATA_FILE, TABLE_NAME

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s]: %(message)s')
logger = logging.getLogger(__name__)

def run_migration():
    """
    Creates the database schema and imports crime data from CSV.
    """
    logger.info("Starting database migration...")

    # 1. Ensure PostGIS extension exists
    try:
        with engine.connect() as conn:
            logger.info("Ensuring PostGIS extension is enabled...")
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis;"))
            conn.commit()
    except Exception as e:
        logger.warning(f"Could not enable PostGIS extension (might already exist or permission denied): {e}")

    # 2. Create tables
    logger.info(f"Creating table '{TABLE_NAME}' based on SQLAlchemy models...")
    Base.metadata.create_all(bind=engine)

    # 3. Load data from CSV
    if not os.path.exists(DATA_FILE):
        logger.error(f"CSV file not found at: {DATA_FILE}")
        return

    logger.info(f"Loading data from {DATA_FILE}...")
    try:
        usecols = [
            'DR_NO', 'DATE OCC', 'TIME OCC', 'AREA', 'AREA NAME',
            'Crm Cd Desc', 'Vict Age', 'Vict Sex', 'Premis Desc',
            'Weapon Used Cd', 'Weapon Desc', 'Status Desc',
            'LAT', 'LON', 'LOCATION'
        ]
        df = pd.read_csv(DATA_FILE, usecols=usecols, low_memory=False)
        logger.info(f"Loaded {len(df)} rows from CSV.")
    except Exception as e:
        logger.error(f"Error reading CSV: {e}")
        return

    # 4. Clean and filter data
    logger.info("Cleaning data (removing zero coordinates and invalid dates)...")
    df = df[(df['LAT'] != 0) & (df['LON'] != 0)]
    df = df.dropna(subset=['LAT', 'LON', 'DATE OCC'])
    
    # Filter to LA bounds for optimization
    df = df[
        (df['LAT'] >= 33.7) & (df['LAT'] <= 34.35) &
        (df['LON'] >= -118.7) & (df['LON'] <= -118.15)
    ]
    
    # Convert DATE OCC to datetime
    df['DATE OCC'] = pd.to_datetime(df['DATE OCC'], format='mixed', errors='coerce')
    df = df.dropna(subset=['DATE OCC'])
    
    logger.info(f"Cleaned data size: {len(df)} rows.")

    # 5. Insert into Database
    logger.info("Importing data into PostgreSQL using COPY command (optimized)...")
    
    # Explicitly reorder columns to match the target table order
    cols_order = [
        'DR_NO', 'DATE OCC', 'TIME OCC', 'AREA', 'AREA NAME',
        'Crm Cd Desc', 'Vict Age', 'Vict Sex', 'Premis Desc',
        'Weapon Used Cd', 'Weapon Desc', 'Status Desc',
        'LAT', 'LON', 'LOCATION'
    ]
    df = df[cols_order]
    
    import io
    # Prepare data for COPY
    output = io.StringIO()
    df.to_csv(output, sep='\t', header=False, index=False)
    output.seek(0)
    
    try:
        # Use psycopg2 COPY for extreme speed
        # We specify columns explicitly to avoid mismatch with 'geom' column
        cols = [
            '"DR_NO"', '"DATE OCC"', '"TIME OCC"', '"AREA"', '"AREA NAME"',
            '"Crm Cd Desc"', '"Vict Age"', '"Vict Sex"', '"Premis Desc"',
            '"Weapon Used Cd"', '"Weapon Desc"', '"Status Desc"',
            '"LAT"', '"LON"', '"LOCATION"'
        ]
        col_string = ", ".join(cols)
        
        with engine.raw_connection() as conn:
            with conn.cursor() as cur:
                cur.copy_expert(f"COPY \"{TABLE_NAME}\" ({col_string}) FROM STDIN WITH (FORMAT CSV, DELIMITER '\t', NULL '')", output)
            conn.commit()
        logger.info("Data import completed.")
    except Exception as e:
        logger.error(f"Error during data import: {e}")
        return

    # 6. Post-processing: Populate 'geom' column and create spatial index
    logger.info("Populating PostGIS geometry column...")
    try:
        with engine.connect() as conn:
            # Update geom from LAT/LON
            conn.execute(text(f"""
                UPDATE "{TABLE_NAME}" 
                SET geom = ST_SetSRID(ST_Point("LON", "LAT"), 4326)
                WHERE geom IS NULL;
            """))
            
            # Create spatial index if not exists
            logger.info("Creating spatial index on 'geom' column...")
            conn.execute(text(f'CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_geom ON "{TABLE_NAME}" USING GIST (geom);'))
            
            conn.commit()
            logger.info("Spatial indexing completed.")
    except Exception as e:
        logger.error(f"Error during spatial post-processing: {e}")

    logger.info("Migration finished successfully!")

if __name__ == "__main__":
    run_migration()
