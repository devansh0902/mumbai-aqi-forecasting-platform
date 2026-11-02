from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    UniqueConstraint
)
from sqlalchemy.orm import relationship
from app.db.base import Base


class Station(Base):

    __tablename__ = "stations"
    __table_args__ = (
        UniqueConstraint(
            "source_name",
            "source_station_id",
            name="uq_station_source_external_id"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    station_type = Column(String(100), nullable=False)

    name = Column(String(150), nullable=False)

    city = Column(String(100), nullable=False)

    latitude = Column(Float, nullable=False)

    longitude = Column(Float, nullable=False)
        
    readings = relationship("AirQualityReading",back_populates="station",cascade="all, delete-orphan")

    source_name = Column(String(50),nullable=True)

    source_station_id = Column(String(100),nullable=True)