from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models import AirQualityReading
from app.services import historical_ingestion


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://")
    session_factory = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)
    session = session_factory()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


class LegacySensorClient:
    def __init__(self, headers=None, timeout=None):
        self.measurement_pages = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        pass

    def get(self, url, params=None):
        if url.endswith("/locations/6927"):
            return FakeResponse({
                "results": [{
                    "id": 6927,
                    "name": "Colaba",
                    "coordinates": {
                        "latitude": 18.9067,
                        "longitude": 72.8147,
                    },
                    "sensors": [{
                        "id": 20143,
                        "parameter": {
                            "name": "pm25",
                            "units": "µg/m³",
                        },
                    }],
                }],
            })

        if url.endswith("/sensors/20143/measurements"):
            self.measurement_pages.append(params["page"])
            if params["page"] == 1:
                return FakeResponse({
                    "results": [{
                        "value": 18.5,
                        "period": {
                            "datetimeFrom": {
                                "utc": "2019-06-28T05:30:00Z",
                            },
                        },
                    }],
                })
            return FakeResponse({"results": []})

        raise ValueError(f"Unexpected OpenAQ URL: {url}")


def test_backfill_includes_legacy_pm_sensor(db_session, monkeypatch):
    client = LegacySensorClient()
    monkeypatch.setattr(
        historical_ingestion,
        "OPENAQ_API_KEY",
        "test-api-key",
    )
    monkeypatch.setattr(
        historical_ingestion.httpx,
        "Client",
        lambda **kwargs: client,
    )

    summary = historical_ingestion.backfill_openaq_location(
        db=db_session,
        datetime_from=datetime(2019, 6, 28, tzinfo=timezone.utc),
        datetime_to=datetime(2019, 6, 29, tzinfo=timezone.utc),
        location_id=6927,
        page_limit=1,
    )

    reading = db_session.query(AirQualityReading).one()
    assert summary["sensors_checked"] == 1
    assert summary["inserted"] == 1
    assert reading.pollutant == "PM2.5"
    assert reading.source_sensor_id == "20143"
    assert client.measurement_pages == [1, 2]
