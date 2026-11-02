from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    field_validator,
    model_validator
)


class AirQualityReadingCreate(BaseModel):

    station_id: int = Field(gt=0)

    pollutant: Literal[
        "PM2.5",
        "PM10",
        "NO2",
        "SO2",
        "CO",
        "O3"
    ]

    value: float = Field(
    ge=0,
    allow_inf_nan=False
    )   

    unit: Literal["µg/m³", "mg/m³"]

    recorded_at: datetime

    @field_validator("recorded_at")
    @classmethod
    def timestamp_must_include_timezone(cls, value):

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("recorded_at must include a timezone")

        return value

    @model_validator(mode="after")
    def validate_pollutant_unit(self):

        expected_units = {
            "PM2.5": "µg/m³",
            "PM10": "µg/m³",
            "NO2": "µg/m³",
            "SO2": "µg/m³",
            "O3": "µg/m³",
            "CO": "mg/m³"
        }

        expected_unit = expected_units[self.pollutant]

        if self.unit != expected_unit:
            raise ValueError(
                f"{self.pollutant} must use {expected_unit}"
            )

        return self


class AirQualityReadingResponse(BaseModel):

    id: int
    station_id: int
    pollutant: str
    value: float
    unit: str
    recorded_at: datetime

    model_config = ConfigDict(from_attributes=True)