def test_home_endpoint(client):

    response = client.get("/")

    assert response.status_code == 200

    assert response.json()["status"] == "Backend is running"


def test_create_station(client):

    station_data = {
        "station_type": "Government",
        "name": "Bandra Monitoring Station",
        "city": "Mumbai",
        "latitude": 19.0544,
        "longitude": 72.8402
    }

    response = client.post(
        "/api/v1/stations",
        json=station_data
    )

    assert response.status_code == 200

    data = response.json()

    assert data["name"] == "Bandra Monitoring Station"
    assert data["city"] == "Mumbai"
    assert "id" in data


def test_station_crud(client):

    station_data = {
        "station_type": "Government",
        "name": "Test Station",
        "city": "Mumbai",
        "latitude": 19.0544,
        "longitude": 72.8402
    }

    # CREATE
    create_response = client.post(
        "/api/v1/stations",
        json=station_data
    )

    assert create_response.status_code == 200

    station_id = create_response.json()["id"]

    # READ
    get_response = client.get(
        f"/api/v1/stations/{station_id}"
    )

    assert get_response.status_code == 200

    # UPDATE
    station_data["name"] = "Updated Test Station"

    update_response = client.put(
        f"/api/v1/stations/{station_id}",
        json=station_data
    )

    assert update_response.status_code == 200

    assert update_response.json()["name"] == "Updated Test Station"

    # DELETE
    delete_response = client.delete(
        f"/api/v1/stations/{station_id}"
    )

    assert delete_response.status_code == 200

    # VERIFY DELETION
    final_response = client.get(
        f"/api/v1/stations/{station_id}"
    )

    assert final_response.status_code == 404