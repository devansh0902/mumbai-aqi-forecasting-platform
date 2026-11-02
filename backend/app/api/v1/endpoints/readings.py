from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Station, AirQualityReading

from app.schemas.air_quality_reading import (
    AirQualityReadingCreate,
    AirQualityReadingResponse
)


router = APIRouter()


# CREATE a reading
@router.post(
    "/readings",
    response_model=AirQualityReadingResponse
)
def create_reading(
    reading: AirQualityReadingCreate,
    db: Session = Depends(get_db)
):

    # Check whether the station exists
    station = db.query(Station).filter(
        Station.id == reading.station_id
    ).first()

    if station is None:
        raise HTTPException(
            status_code=404,
            detail="Monitoring station not found"
        )

    db_reading = AirQualityReading(
        station_id=reading.station_id,
        pollutant=reading.pollutant,
        value=reading.value,
        unit=reading.unit,
        recorded_at=reading.recorded_at
    )

    db.add(db_reading)
    db.commit()
    db.refresh(db_reading)

    return db_reading


# READ all readings, with optional filters
@router.get(
    "/readings",
    response_model=list[AirQualityReadingResponse]
)
def get_readings(
    station_id: Optional[int] = None,
    pollutant: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db)
):

    query = db.query(AirQualityReading)

    if station_id is not None:
        query = query.filter(
            AirQualityReading.station_id == station_id
        )

    if pollutant is not None:
        query = query.filter(
            AirQualityReading.pollutant == pollutant
        )

    return query.order_by(
        AirQualityReading.recorded_at.desc()
    ).limit(limit).all()


# READ one reading
@router.get(
    "/readings/{reading_id}",
    response_model=AirQualityReadingResponse
)
def get_reading(
    reading_id: int,
    db: Session = Depends(get_db)
):

    reading = db.query(AirQualityReading).filter(
        AirQualityReading.id == reading_id
    ).first()

    if reading is None:
        raise HTTPException(
            status_code=404,
            detail="Air quality reading not found"
        )

    return reading


# DELETE one reading
@router.delete("/readings/{reading_id}")
def delete_reading(
    reading_id: int,
    db: Session = Depends(get_db)
):

    reading = db.query(AirQualityReading).filter(
        AirQualityReading.id == reading_id
    ).first()

    if reading is None:
        raise HTTPException(
            status_code=404,
            detail="Air quality reading not found"
        )

    db.delete(reading)
    db.commit()

    return {
        "message": "Air quality reading deleted successfully"
    }