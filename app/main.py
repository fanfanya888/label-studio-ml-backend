from fastapi import FastAPI

from app.api.routes import router
from app.core.config import settings

app = FastAPI(
    title=settings.app_name,
    debug=settings.app_debug,
    version=settings.model_version,
)
app.include_router(router)


@app.get("/")
async def root() -> dict:
    return {
        "service": settings.app_name,
        "status": "running",
        "model_version": settings.model_version,
    }

