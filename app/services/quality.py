from dataclasses import dataclass

import cv2
import numpy as np

from app.core.config import settings
from app.core.constants import QUALITY_PASS, QUALITY_REJECT_BLUR, QUALITY_REJECT_EXPOSURE


@dataclass
class QualityAssessment:
    label: str
    score: float
    metrics: dict[str, float | int]


def analyze_image_quality(image_bytes: bytes) -> QualityAssessment:
    np_buffer = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(np_buffer, cv2.IMREAD_COLOR)
    if image is None:
        return QualityAssessment(
            label=QUALITY_REJECT_BLUR,
            score=0.1,
            metrics={"decode_ok": 0},
        )

    height, width = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blur_value = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(np.mean(gray))
    min_side = min(width, height)

    metrics = {
        "width": int(width),
        "height": int(height),
        "min_side": int(min_side),
        "blur": round(blur_value, 3),
        "brightness": round(brightness, 3),
    }

    if min_side < settings.min_resolution or blur_value < settings.blur_threshold:
        return QualityAssessment(label=QUALITY_REJECT_BLUR, score=0.35, metrics=metrics)
    if brightness < settings.dark_threshold or brightness > settings.bright_threshold:
        return QualityAssessment(label=QUALITY_REJECT_EXPOSURE, score=0.45, metrics=metrics)
    return QualityAssessment(label=QUALITY_PASS, score=0.8, metrics=metrics)

