from sqlalchemy import (
    Column,
    BigInteger,
    Integer,
    String,
    Float,
    DateTime,
    ForeignKey,
    UniqueConstraint
)
from sqlalchemy.orm import relationship

from app.db.base import Base


ID_TYPE = BigInteger().with_variant(Integer, "sqlite")


class AirQualityReading(Base):
    __tablename__ = "air_quality_readings"

    __table_args__ = (
        UniqueConstraint(
            "station_id",
            "source_name",
            "source_sensor_id",
            "recorded_at",
            name="uq_reading_source_sensor_timestamp"
        ),
    )

    id = Column(ID_TYPE, primary_key=True, index=True)
    station_id = Column(
        BigInteger,
        ForeignKey("stations.id"),
        nullable=False
    )

    pollutant = Column(String(20), nullable=False)
    value = Column(Float, nullable=False)
    unit = Column(String(20), nullable=False)
    recorded_at = Column(DateTime(timezone=True), nullable=False)

    source_name = Column(String(50), nullable=True)
    source_sensor_id = Column(String(100), nullable=True)

    station = relationship(
        "Station",
        back_populates="readings"
    )