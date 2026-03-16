import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


def _get_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Label Studio ML Backend")
    app_env: str = os.getenv("APP_ENV", "dev")
    app_host: str = os.getenv("APP_HOST", "0.0.0.0")
    app_port: int = _get_int("APP_PORT", 8000)
    app_debug: bool = _get_bool("APP_DEBUG", False)
    model_version: str = os.getenv("MODEL_VERSION", "v0.1.0")

    label_studio_url: str = os.getenv("LABEL_STUDIO_URL", "").rstrip("/")
    label_studio_api_token: str = os.getenv("LABEL_STUDIO_API_TOKEN", "")
    image_field_name: str = os.getenv("IMAGE_FIELD_NAME", "image")
    max_concurrency: int = _get_int("MAX_CONCURRENCY", 5)

    llm_base_url: str = os.getenv("LLM_BASE_URL", "").rstrip("/")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "")
    llm_timeout_sec: float = _get_float("LLM_TIMEOUT_SEC", 30.0)
    llm_image_input_mode: str = os.getenv("LLM_IMAGE_INPUT_MODE", "base64")

    min_resolution: int = _get_int("QUALITY_MIN_RESOLUTION", 512)
    blur_threshold: float = _get_float("QUALITY_BLUR_THRESHOLD", 80.0)
    dark_threshold: float = _get_float("QUALITY_DARK_THRESHOLD", 40.0)
    bright_threshold: float = _get_float("QUALITY_BRIGHT_THRESHOLD", 220.0)


settings = Settings()

