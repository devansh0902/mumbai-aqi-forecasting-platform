import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models import Station, AirQualityReading
from app.services import ingestion


# Create a separate temporary SQLite database for these tests.
@pytest.fixture
def db_session():
    engine = create_engine("sqlite://")

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine
    )

    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()

    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# Simulate an OpenAQ API response.
class FakeResponse:

    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


# Simulate the OpenAQ HTTP client.
class FakeOpenAQClient:

    def __init__(self, headers=None, timeout=None, reading_value=12.5):
        self.reading_value = reading_value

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
                        "longitude": 72.8147
                    },
                    "sensors": [{
                        "id": 12345,
                        "parameter": {
                            "name": "pm25",
                            "displayName": "PM2.5",
                            "units": "µg/m³"
                        }
                    }]
                }]
            })

        if url.endswith("/locations/6927/latest"):
            return FakeResponse({
                "results": [{
                    "sensorsId": 12345,
                    "value": self.reading_value,
                    "datetime": {
                        "utc": "2026-01-01T00:00:00Z"
                    }
                }]
            })

        raise ValueError("Unexpected OpenAQ URL: " + url)


def test_ingestion_inserts_new_reading(db_session, monkeypatch):

    monkeypatch.setattr(
        ingestion,
        "OPENAQ_API_KEY",
        "test-api-key"
    )

    monkeypatch.setattr(
        ingestion.httpx,
        "Client",
        FakeOpenAQClient
    )

    summary = ingestion.ingest_openaq_location(
        db=db_session,
        location_id=6927
    )

    assert summary["retrieved"] == 1
    assert summary["inserted"] == 1
    assert summary["duplicates"] == 0
    assert summary["rejected"] == 0

    saved_reading = db_session.query(
        AirQualityReading
    ).first()

    assert saved_reading is not None
    assert saved_reading.pollutant == "PM2.5"
    assert saved_reading.value == 12.5
    assert saved_reading.unit == "µg/m³"


def test_ingestion_skips_duplicate_reading(db_session, monkeypatch):

    monkeypatch.setattr(
        ingestion,
        "OPENAQ_API_KEY",
        "test-api-key"
    )

    monkeypatch.setattr(
        ingestion.httpx,
        "Client",
        FakeOpenAQClient
    )

    first_summary = ingestion.ingest_openaq_location(
        db=db_session,
        location_id=6927
    )

    second_summary = ingestion.ingest_openaq_location(
        db=db_session,
        location_id=6927
    )

    assert first_summary["inserted"] == 1
    assert second_summary["inserted"] == 0
    assert second_summary["duplicates"] == 1

    total_readings = db_session.query(
        AirQualityReading
    ).count()

    assert total_readings == 1


def test_ingestion_rejects_invalid_reading(db_session, monkeypatch):

    monkeypatch.setattr(
        ingestion,
        "OPENAQ_API_KEY",
        "test-api-key"
    )

    class InvalidReadingClient(FakeOpenAQClient):

        def __init__(self, headers=None, timeout=None):
            super().__init__(
                headers=headers,
                timeout=timeout,
                reading_value=float("nan")
            )

    monkeypatch.setattr(
        ingestion.httpx,
        "Client",
        InvalidReadingClient
    )

    summary = ingestion.ingest_openaq_location(
        db=db_session,
        location_id=6927
    )

    assert summary["retrieved"] == 1
    assert summary["inserted"] == 0
    assert summary["rejected"] == 1

    total_readings = db_session.query(
        AirQualityReading
    ).count()

    assert total_readings == 0