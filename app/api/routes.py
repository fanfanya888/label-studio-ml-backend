from fastapi import APIRouter, Header

from app.core.config import settings
from app.schemas.label_studio import PredictRequest, PredictResponse
from app.services.prediction import PredictionService

router = APIRouter()
prediction_service = PredictionService()


@router.get("/health")
async def health() -> dict:
    return {"status": "ok", "model_version": settings.model_version}


@router.post("/setup")
async def setup() -> dict:
    return {
        "status": "ok",
        "model_version": settings.model_version,
        "message": "Custom FastAPI ML backend is ready.",
    }


@router.post("/predict", response_model=PredictResponse)
async def predict(
    payload: PredictRequest,
    authorization: str | None = Header(default=None),
) -> PredictResponse:
    results = await prediction_service.predict_tasks(
        tasks=payload.tasks,
        auth_header=authorization,
    )
    return PredictResponse(results=results, model_version=settings.model_version)


@router.post("/train")
async def train() -> dict:
    return {"status": "not_implemented", "message": "Training endpoint is not implemented yet."}

