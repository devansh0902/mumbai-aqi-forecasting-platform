from datetime import datetime, timezone

from app.models import Station


def create_test_station(client):

    station_data = {
        "station_type": "Government",
        "name": "Test Monitoring Station",
        "city": "Mumbai",
        "latitude": 19.0544,
        "longitude": 72.8402
    }

    response = client.post(
        "/api/v1/stations",
        json=station_data
    )

    assert response.status_code == 200

    return response.json()["id"]


def test_create_reading(client):

    station_id = create_test_station(client)

    reading_data = {
        "station_id": station_id,
        "pollutant": "PM2.5",
        "value": 45.2,
        "unit": "µg/m³",
        "recorded_at": "2026-11-02T12:00:00+05:30"
    }

    response = client.post(
        "/api/v1/readings",
        json=reading_data
    )

    assert response.status_code == 200
    assert response.json()["pollutant"] == "PM2.5"
    assert response.json()["station_id"] == station_id


def test_get_readings(client):

    station_id = create_test_station(client)

    response = client.post(
        "/api/v1/readings",
        json={
            "station_id": station_id,
            "pollutant": "PM10",
            "value": 78.4,
            "unit": "µg/m³",
            "recorded_at": "2026-11-02T12:00:00+05:30"
        }
    )

    assert response.status_code == 200

    readings_response = client.get(
        "/api/v1/readings"
    )

    assert readings_response.status_code == 200
    assert len(readings_response.json()) == 1


def test_invalid_pollutant(client):

    station_id = create_test_station(client)

    response = client.post(
        "/api/v1/readings",
        json={
            "station_id": station_id,
            "pollutant": "INVALID",
            "value": 45.2,
            "unit": "µg/m³",
            "recorded_at": "2026-11-02T12:00:00+05:30"
        }
    )

    assert response.status_code == 422


def test_reading_for_nonexistent_station(client):

    response = client.post(
        "/api/v1/readings",
        json={
            "station_id": 999999,
            "pollutant": "PM2.5",
            "value": 45.2,
            "unit": "µg/m³",
            "recorded_at": "2026-11-02T12:00:00+05:30"
        }
    )

    assert response.status_code == 404


def test_delete_reading(client):

    station_id = create_test_station(client)

    response = client.post(
        "/api/v1/readings",
        json={
            "station_id": station_id,
            "pollutant": "PM2.5",
            "value": 45.2,
            "unit": "µg/m³",
            "recorded_at": "2026-11-02T12:00:00+05:30"
        }
    )

    reading_id = response.json()["id"]

    delete_response = client.delete(
        f"/api/v1/readings/{reading_id}"
    )

    assert delete_response.status_code == 200

    get_response = client.get(
        f"/api/v1/readings/{reading_id}"
    )

    assert get_response.status_code == 404

def test_filter_readings_by_pollutant(client):

    station_id = create_test_station(client)

    for pollutant, value in [
        ("PM2.5", 45.2),
        ("PM10", 78.4)
    ]:

        client.post(
            "/api/v1/readings",
            json={
                "station_id": station_id,
                "pollutant": pollutant,
                "value": value,
                "unit": "µg/m³",
                "recorded_at": "2026-11-02T12:00:00+05:30"
            }
        )

    response = client.get(
        "/api/v1/readings?pollutant=PM2.5"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["pollutant"] == "PM2.5"

def test_reject_incorrect_pollutant_unit(client):

    station_id = create_test_station(client)

    response = client.post(
        "/api/v1/readings",
        json={
            "station_id": station_id,
            "pollutant": "PM2.5",
            "value": 45.0,
            "unit": "mg/m³",
            "recorded_at": "2026-11-02T12:00:00+05:30"
        }
    )

    assert response.status_code == 422


def test_accept_correct_co_unit(client):

    station_id = create_test_station(client)

    response = client.post(
        "/api/v1/readings",
        json={
            "station_id": station_id,
            "pollutant": "CO",
            "value": 1.2,
            "unit": "mg/m³",
            "recorded_at": "2026-11-02T12:00:00+05:30"
        }
    )

    assert response.status_code == 200

def test_reject_negative_reading(client):

    station_id = create_test_station(client)

    response = client.post(
        "/api/v1/readings",
        json={
            "station_id": station_id,
            "pollutant": "PM2.5",
            "value": -10,
            "unit": "µg/m³",
            "recorded_at": "2026-11-02T12:00:00+05:30"
        }
    )

    assert response.status_code == 422

def test_reject_nan_reading(client):

    station_id = create_test_station(client)

    response = client.post(
        "/api/v1/readings",
        json={
            "station_id": station_id,
            "pollutant": "PM2.5",
            "value": "NaN",
            "unit": "µg/m³",
            "recorded_at": "2026-11-02T12:00:00+05:30"
        }
    )

    assert response.status_code == 422


def test_reject_infinite_reading(client):

    station_id = create_test_station(client)

    response = client.post(
        "/api/v1/readings",
        json={
            "station_id": station_id,
            "pollutant": "PM2.5",
            "value": "Infinity",
            "unit": "µg/m³",
            "recorded_at": "2026-11-02T12:00:00+05:30"
        }
    )

    assert response.status_code == 422

    