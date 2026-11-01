
from fastapi import APIRouter

router = APIRouter()


@router.get("/project-info")
def get_project_info():

    return {
        "project": "Mumbai AQI Forecasting Platform",
        "forecast_pollutants": ["PM2.5", "PM10"],
        "forecast_horizons": [24, 48, 72],
        "backend": "FastAPI"
    }
