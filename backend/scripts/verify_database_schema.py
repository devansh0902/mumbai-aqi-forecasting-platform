from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import inspect, text
from app.db.database import engine

inspector = inspect(engine)

print("TABLES:", inspector.get_table_names())

with engine.connect() as connection:
    stations = connection.execute(
        text("""
            SELECT id, name, city, station_type
            FROM stations
        """)
    ).fetchall()

    print("\nEXISTING STATIONS:")
    for station in stations:
        print(station)

    reading_count = connection.execute(
        text("SELECT COUNT(*) FROM air_quality_readings")
    ).scalar()

    print("\nREADING COUNT:", reading_count)

    version = connection.execute(
        text("SELECT version_num FROM alembic_version")
    ).scalar()

    print("\nALEMBIC VERSION:", version)

print("\nDATABASE VERIFICATION COMPLETE")