import uuid

from app.core.constants import CATEGORY_INSECT, CATEGORY_WEED
from app.services.llm import LLMPrediction
from app.services.quality import QualityAssessment


def _result_item(
    from_name: str,
    to_name: str,
    result_type: str,
    value: dict,
) -> dict:
    return {
        "id": str(uuid.uuid4()),
        "from_name": from_name,
        "to_name": to_name,
        "type": result_type,
        "origin": "prediction",
        "value": value,
    }


def build_ls_result(
    quality: QualityAssessment,
    llm_prediction: LLMPrediction,
    image_to_name: str = "image",
) -> list[dict]:
    result: list[dict] = []

    result.append(
        _result_item(
            from_name="quality",
            to_name=image_to_name,
            result_type="choices",
            value={"choices": [quality.label]},
        )
    )

    if llm_prediction.chinese_name:
        result.append(
            _result_item(
                from_name="chinese_name",
                to_name=image_to_name,
                result_type="textarea",
                value={"text": [llm_prediction.chinese_name]},
            )
        )
    if llm_prediction.latin_name:
        result.append(
            _result_item(
                from_name="latin_name",
                to_name=image_to_name,
                result_type="textarea",
                value={"text": [llm_prediction.latin_name]},
            )
        )

    result.append(
        _result_item(
            from_name="category",
            to_name=image_to_name,
            result_type="choices",
            value={"choices": [llm_prediction.category]},
        )
    )

    if llm_prediction.category == CATEGORY_INSECT and llm_prediction.insect_view:
        result.append(
            _result_item(
                from_name="insect_view",
                to_name=image_to_name,
                result_type="choices",
                value={"choices": llm_prediction.insect_view},
            )
        )

    if llm_prediction.category == CATEGORY_WEED and llm_prediction.plant_view:
        result.append(
            _result_item(
                from_name="plant_view",
                to_name=image_to_name,
                result_type="choices",
                value={"choices": llm_prediction.plant_view},
            )
        )

    return result

