from typing import Any

from pydantic import BaseModel, Field


class LabelStudioTask(BaseModel):
    id: int | str | None = None
    data: dict[str, Any] = Field(default_factory=dict)
    annotations: list[dict[str, Any]] = Field(default_factory=list)
    predictions: list[dict[str, Any]] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)


class PredictRequest(BaseModel):
    tasks: list[LabelStudioTask]
    project: int | str | None = None
    label_config: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)


class PredictionItem(BaseModel):
    model_version: str
    score: float = 0.5
    result: list[dict[str, Any]] = Field(default_factory=list)


class PredictResponse(BaseModel):
    results: list[PredictionItem]
    model_version: str

