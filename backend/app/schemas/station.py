
from pydantic import BaseModel, Field


class StationCreate(BaseModel):

    station_type: str = Field(
        min_length=2,
        max_length=100
    )

    name: str = Field(
        min_length=2,
        max_length=150
    )

    city: str = Field(
        min_length=2,
        max_length=100
    )

    latitude: float = Field(
        ge=-90,
        le=90
    )

    longitude: float = Field(
        ge=-180,
        le=180
    )
class StationResponse(StationCreate):

    id: int