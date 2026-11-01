
from fastapi import APIRouter, status

from app.schemas.station import StationCreate, StationResponse

router = APIRouter()

# Temporary in-memory storage.
# We will replace this with PostgreSQL later.
stations = []


@router.post(
    "/stations",
    response_model=StationResponse,
    status_code=status.HTTP_201_CREATED
)
def create_station(station: StationCreate):

    new_station = {
        "id": len(stations) + 1,
        **station.model_dump()
    }

    stations.append(new_station)

    return new_station


from fastapi import Query


@router.get("/stations")
def get_stations(
    city: str | None = Query(default=None)
):

    if city:
        filtered_stations = [
            station for station in stations
            if station["city"].lower() == city.lower()
        ]

        return filtered_stations

    return stations




from fastapi import HTTPException, Path


@router.get("/stations/{station_id}")
def get_station(
    station_id: int = Path(gt=0)
):

    for station in stations:

        if station["id"] == station_id:
            return station

    raise HTTPException(
        status_code=404,
        detail="Station not found"
    )





@router.put(
    "/stations/{station_id}",
    response_model=StationResponse
)
def update_station(
    station_id: int,
    updated_station: StationCreate
):

    for index, station in enumerate(stations):

        if station["id"] == station_id:

            stations[index] = {
                "id": station_id,
                **updated_station.model_dump()
            }

            return stations[index]

    raise HTTPException(
        status_code=404,
        detail="Station not found"
    )




from fastapi import Response, status


@router.delete(
    "/stations/{station_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_station(station_id: int):

    for index, station in enumerate(stations):

        if station["id"] == station_id:

            stations.pop(index)

            return Response(status_code=status.HTTP_204_NO_CONTENT)

    raise HTTPException(
        status_code=404,
        detail="Station not found"
    )