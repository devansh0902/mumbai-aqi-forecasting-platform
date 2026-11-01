from fastapi import APIRouter
router = APIRouter()


@router.get("/air_quality/status")
def status():
    return {
        
    "module": "Air Quality",
    "status": "under development",
    "pollutants": ["PM2.5", "PM10"]
}
    