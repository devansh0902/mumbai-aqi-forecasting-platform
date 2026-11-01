
from fastapi import FastAPI

from app.api.v1.router import api_router

app = FastAPI(
    title="Mumbai AQI Forecasting Platform",
    description="An air quality forecasting and explainability platform for Mumbai.",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to Mumbai AQI Forecasting Platform",
        "status": "Backend is running"
    }


# Register all version 1 API endpoints
app.include_router(
    api_router,
    prefix="/api/v1"
)
