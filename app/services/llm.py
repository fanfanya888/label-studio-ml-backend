import base64
import imghdr
import json
import logging
import re
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.constants import (
    CATEGORY_INSECT,
    CATEGORY_WEED,
    INSECT_VIEW_OPTIONS,
    PLANT_VIEW_OPTIONS,
)

logger = logging.getLogger(__name__)

PASS_REQUIREMENT_TEXT = "符合过关要求"

TARGET_SPECIES: dict[str, dict[str, str]] = {
    "spodoptera frugiperda": {
        "chinese_name": "草地贪夜蛾",
        "latin_name": "Spodoptera frugiperda",
    },
    "hyphantria cunea": {
        "chinese_name": "美国白蛾",
        "latin_name": "Hyphantria cunea",
    },
    "acleris variana": {
        "chinese_name": "东部黑头芽卷蛾",
        "latin_name": "Acleris variana",
    },
}

SPECIES_ALIASES = {
    "spodoptera frugiperda": "spodoptera frugiperda",
    "fall armyworm": "spodoptera frugiperda",
    "秋行军虫": "spodoptera frugiperda",
    "草地贪夜蛾": "spodoptera frugiperda",
    "hyphantria cunea": "hyphantria cunea",
    "fall webworm": "hyphantria cunea",
    "american white moth": "hyphantria cunea",
    "美国白蛾": "hyphantria cunea",
    "acleris variana": "acleris variana",
    "eastern blackheaded budworm": "acleris variana",
    "东部黑头芽卷蛾": "acleris variana",
}


class LLMPrediction(BaseModel):
    chinese_name: str = ""
    latin_name: str = ""
    category: str = CATEGORY_WEED
    insect_view: list[str] = Field(default_factory=list)
    plant_view: list[str] = Field(default_factory=list)


def _normalize_species_name(text: str) -> str:
    lowered = re.sub(r"\s+", " ", text.strip().lower())
    lowered = re.sub(r"[^a-z\u4e00-\u9fff ]+", "", lowered)
    return SPECIES_ALIASES.get(lowered, "")


def _apply_species_policy(prediction: LLMPrediction) -> LLMPrediction:
    normalized = _normalize_species_name(prediction.latin_name)
    if not normalized:
        normalized = _normalize_species_name(prediction.chinese_name)

    if normalized and normalized in TARGET_SPECIES:
        target = TARGET_SPECIES[normalized]
        return LLMPrediction(
            chinese_name=target["chinese_name"],
            latin_name=target["latin_name"],
            category=CATEGORY_INSECT,
            insect_view=prediction.insect_view,
            plant_view=[],
        )

    return LLMPrediction(
        chinese_name=PASS_REQUIREMENT_TEXT,
        latin_name=PASS_REQUIREMENT_TEXT,
        category=prediction.category,
        insect_view=prediction.insect_view,
        plant_view=prediction.plant_view,
    )


def _extract_json_object(text: str) -> dict[str, Any]:
    text = text.strip()
    fenced = re.search(
        r"```(?:json)?\s*(\{.*?\})\s*```",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if fenced:
        text = fenced.group(1).strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return {}
    candidate = match.group(0)
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        try:
            return json.loads(candidate.replace("'", '"'))
        except json.JSONDecodeError:
            return {}


def _pick_string(raw: dict[str, Any], keys: list[str]) -> str:
    for key in keys:
        value = raw.get(key)
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return ""


def _sanitize_payload(raw: dict[str, Any]) -> LLMPrediction:
    category = raw.get("category")
    if category not in {CATEGORY_INSECT, CATEGORY_WEED}:
        category = CATEGORY_WEED

    raw_insect = raw.get("insect_view", [])
    raw_plant = raw.get("plant_view", [])
    if isinstance(raw_insect, str):
        raw_insect = [raw_insect]
    if isinstance(raw_plant, str):
        raw_plant = [raw_plant]

    insect_view = [item for item in raw_insect if item in INSECT_VIEW_OPTIONS]
    plant_view = [item for item in raw_plant if item in PLANT_VIEW_OPTIONS]

    chinese_name = _pick_string(raw, ["chinese_name", "chinese", "cn_name", "name_zh"])
    latin_name = _pick_string(raw, ["latin_name", "latin", "scientific_name"])
    if not chinese_name:
        chinese_name = "UNKNOWN"
    if not latin_name:
        latin_name = "UNKNOWN"

    prediction = LLMPrediction(
        chinese_name=chinese_name,
        latin_name=latin_name,
        category=category,
        insect_view=insect_view,
        plant_view=plant_view,
    )
    return _apply_species_policy(prediction)


def _fallback_from_image_name(image_url: str) -> LLMPrediction:
    lowered = image_url.lower()
    category = CATEGORY_WEED
    if any(key in lowered for key in ["insect", "bug", "moth", "beetle", "fly", "ant"]):
        category = CATEGORY_INSECT
    return LLMPrediction(
        chinese_name="UNKNOWN",
        latin_name="UNKNOWN",
        category=category,
    )


def _encode_image_to_data_url(image_bytes: bytes) -> str:
    kind = imghdr.what(None, h=image_bytes) or "jpeg"
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    return f"data:image/{kind};base64,{b64}"


class LLMClient:
    async def infer(
        self,
        client: httpx.AsyncClient,
        image_url: str,
        image_bytes: bytes,
        quality_label: str,
        quality_metrics: dict[str, float | int],
    ) -> LLMPrediction:
        if not settings.llm_base_url or not settings.llm_api_key or not settings.llm_model:
            return _fallback_from_image_name(image_url)

        prompt = (
            "Return one JSON object only. No markdown. No explanation. "
            "Required keys: chinese_name, latin_name, category, insect_view, plant_view. "
            f"category must be '{CATEGORY_INSECT}' or '{CATEGORY_WEED}'. "
            "Your species identification is a closed-set decision. "
            "Only identify one of these three moth species if the image clearly matches: "
            "Spodoptera frugiperda (草地贪夜蛾 / Fall Armyworm), "
            "Hyphantria cunea (美国白蛾 / Fall Webworm), "
            "Acleris variana (东部黑头芽卷蛾 / Eastern Blackheaded Budworm). "
            "Use the following morphological rules as the primary basis for judgment. "
            "Spodoptera frugiperda: medium to large adult moth, wingspan usually about 32-40 mm, overall gray-brown to brown, forewing often shows a clear white kidney-shaped or teardrop mark near the center, often also a white triangular patch near the wing tip, with darker wavy transverse lines; hindwings are mostly white and semi-transparent with a thin brown margin; resting posture is wings spread or slightly folded and the body looks relatively robust. "
            "Hyphantria cunea: medium-sized moth, wingspan about 25-40 mm, overall mostly pure white or pale white, body is obviously hairy and fluffy, forewings may have scattered small black dots like pepper, but it does not have the large teardrop-like patch seen in Spodoptera frugiperda; hindwings are white and hairy; the insect often looks like a small white fuzzy ball when resting with wings spread. "
            "Acleris variana: the smallest of the three, wingspan about 16-20 mm, body is more slender, forewings are highly variable but often show complex black-white, rusty red, brown mixed stripes or patches, sometimes with dark patch-like markings, and it commonly shows a tortricid resting posture with roof-like folded wings; hindwings are gray-brown rather than clean white. "
            "Fast visual decision rules: pure white plus fluffy plus scattered black dots strongly suggests Hyphantria cunea; gray-brown plus central white teardrop mark plus white apical triangular patch strongly suggests Spodoptera frugiperda; very small size plus complex black-white or rusty patterned wings plus folded tortricid posture strongly suggests Acleris variana. "
            "Comparative rule: body size, dominant wing color, forewing pattern, and resting posture are more important than weak textual clues from file names. "
            "If the image does not clearly match one of those three, do not output any other species name. "
            f"In that case set chinese_name to '{PASS_REQUIREMENT_TEXT}' and latin_name to '{PASS_REQUIREMENT_TEXT}'. "
            "Even when species is not one of the three targets, you still need to judge category and output view fields. "
            "If the image matches one of the three target species, set the exact canonical names for chinese_name and latin_name. "
            f"Allowed insect_view values: {INSECT_VIEW_OPTIONS}. "
            f"Allowed plant_view values: {PLANT_VIEW_OPTIONS}. "
            f"Image quality hint: {quality_label}; metrics: {quality_metrics}."
        )

        content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
        if settings.llm_image_input_mode == "base64":
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": _encode_image_to_data_url(image_bytes)},
                }
            )
        elif settings.llm_image_input_mode == "url":
            content.append({"type": "image_url", "image_url": {"url": image_url}})

        endpoint = f"{settings.llm_base_url}/chat/completions"
        payload = {
            "model": settings.llm_model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": "You are an image labeling assistant. Output JSON only."},
                {"role": "user", "content": content},
            ],
        }
        headers = {
            "Authorization": f"Bearer {settings.llm_api_key}",
            "Content-Type": "application/json",
        }

        try:
            response = await client.post(
                endpoint,
                headers=headers,
                json=payload,
                timeout=settings.llm_timeout_sec,
            )
            response.raise_for_status()
            body = response.json()
            raw_content = body["choices"][0]["message"]["content"]
            if isinstance(raw_content, list):
                raw_text = "".join(str(item.get("text", "")) for item in raw_content)
            else:
                raw_text = str(raw_content)

            extracted = _extract_json_object(raw_text)
            if not extracted:
                logger.warning("LLM returned non-JSON content: %s", raw_text[:300])
                return _fallback_from_image_name(image_url)
            return _sanitize_payload(extracted)
        except Exception as exc:
            logger.exception("LLM inference failed: %s", exc)
            return _fallback_from_image_name(image_url)
