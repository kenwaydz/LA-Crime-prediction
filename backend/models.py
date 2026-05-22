"""
SQLAlchemy models for crime data.
Supports both plain Float LAT/LON and PostGIS Geometry columns.
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, Index
from database import Base
from config import TABLE_NAME

try:
    from geoalchemy2 import Geometry
    HAS_POSTGIS = True
except ImportError:
    HAS_POSTGIS = False


class Crime(Base):
    __tablename__ = TABLE_NAME

    dr_no = Column("DR_NO", Integer, primary_key=True, index=True)
    date_occ = Column("DATE OCC", DateTime, nullable=True)
    time_occ = Column("TIME OCC", Integer)
    area = Column("AREA", Integer)
    area_name = Column("AREA NAME", String, index=True)
    crm_cd_desc = Column("Crm Cd Desc", String, index=True)
    vict_age = Column("Vict Age", Integer)
    vict_sex = Column("Vict Sex", String)
    premis_desc = Column("Premis Desc", String)
    weapon_used_cd = Column("Weapon Used Cd", Float)
    weapon_desc = Column("Weapon Desc", String)
    status_desc = Column("Status Desc", String)
    lat = Column("LAT", Float)
    lon = Column("LON", Float)
    location = Column("LOCATION", String)

    # PostGIS geometry column (optional — gracefully ignored if PostGIS isn't installed)
    if HAS_POSTGIS:
        geom = Column("geom", Geometry(geometry_type='POINT', srid=4326), nullable=True)

    __table_args__ = (
        Index('idx_crime_date', 'DATE OCC'),
        Index('idx_crime_severity_area', 'AREA NAME', 'Crm Cd Desc'),
        Index('idx_crime_coords', 'LAT', 'LON'),
    )

    def to_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
