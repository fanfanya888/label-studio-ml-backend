import asyncio

import httpx

from app.core.config import settings
from app.schemas.label_studio import LabelStudioTask, PredictionItem
from app.services.image_fetcher import fetch_image_bytes
from app.services.llm import LLMClient
from app.services.quality import QualityAssessment, analyze_image_quality
from app.utils.ls_result_builder import build_ls_result


class PredictionService:
    def __init__(self) -> None:
        self.llm_client = LLMClient()

    async def predict_tasks(
        self,
        tasks: list[LabelStudioTask],
        auth_header: str | None = None,
    ) -> list[PredictionItem]:
        semaphore = asyncio.Semaphore(max(1, settings.max_concurrency))
        async with httpx.AsyncClient() as client:
            coros = [
                self._predict_one(
                    client=client,
                    task=task,
                    auth_header=auth_header,
                    semaphore=semaphore,
                )
                for task in tasks
            ]
            return await asyncio.gather(*coros)

    async def _predict_one(
        self,
        client: httpx.AsyncClient,
        task: LabelStudioTask,
        auth_header: str | None,
        semaphore: asyncio.Semaphore,
    ) -> PredictionItem:
        async with semaphore:
            image_url = str(task.data.get(settings.image_field_name, "")).strip()
            if not image_url:
                return PredictionItem(
                    model_version=settings.model_version,
                    score=0.0,
                    result=[],
                )

            try:
                image_bytes = await fetch_image_bytes(client, image_url, auth_header=auth_header)
                quality: QualityAssessment = analyze_image_quality(image_bytes)
                llm_result = await self.llm_client.infer(
                    client=client,
                    image_url=image_url,
                    image_bytes=image_bytes,
                    quality_label=quality.label,
                    quality_metrics=quality.metrics,
                )
                result = build_ls_result(
                    quality=quality,
                    llm_prediction=llm_result,
                    image_to_name=settings.image_field_name,
                )
                return PredictionItem(
                    model_version=settings.model_version,
                    score=quality.score,
                    result=result,
                )
            except Exception:
                return PredictionItem(
                    model_version=settings.model_version,
                    score=0.0,
                    result=[],
                )

