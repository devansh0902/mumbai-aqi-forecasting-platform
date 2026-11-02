from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Station
from app.schemas.station import StationCreate, StationResponse


router = APIRouter()


# CREATE a new station
@router.post("/stations", response_model=StationResponse)
def create_station(
    station: StationCreate,
    db: Session = Depends(get_db)
):

    db_station = Station(
        station_type=station.station_type,
        name=station.name,
        city=station.city,
        latitude=station.latitude,
        longitude=station.longitude
    )

    db.add(db_station)
    db.commit()
    db.refresh(db_station)

    return db_station


# READ all stations
@router.get("/stations", response_model=list[StationResponse])
def get_stations(
    city: Optional[str] = None,
    db: Session = Depends(get_db)
):

    query = db.query(Station)

    if city:
        query = query.filter(Station.city == city)

    return query.all()


# READ one station
@router.get("/stations/{station_id}", response_model=StationResponse)
def get_station(
    station_id: int,
    db: Session = Depends(get_db)
):

    station = db.query(Station).filter(
        Station.id == station_id
    ).first()

    if station is None:
        raise HTTPException(
            status_code=404,
            detail="Station not found"
        )

    return station


# UPDATE a station
@router.put("/stations/{station_id}", response_model=StationResponse)
def update_station(
    station_id: int,
    updated_station: StationCreate,
    db: Session = Depends(get_db)
):

    station = db.query(Station).filter(
        Station.id == station_id
    ).first()

    if station is None:
        raise HTTPException(
            status_code=404,
            detail="Station not found"
        )

    station.station_type = updated_station.station_type
    station.name = updated_station.name
    station.city = updated_station.city
    station.latitude = updated_station.latitude
    station.longitude = updated_station.longitude

    db.commit()
    db.refresh(station)

    return station


# DELETE a station
@router.delete("/stations/{station_id}")
def delete_station(
    station_id: int,
    db: Session = Depends(get_db)
):

    station = db.query(Station).filter(
        Station.id == station_id
    ).first()

    if station is None:
        raise HTTPException(
            status_code=404,
            detail="Station not found"
        )

    db.delete(station)
    db.commit()

    return {
        "message": "Station deleted successfully"
    }