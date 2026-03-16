from urllib.parse import urljoin

import httpx

from app.core.config import settings


def resolve_image_url(raw_url: str) -> str:
    if raw_url.startswith(("http://", "https://")):
        return raw_url
    if raw_url.startswith("/") and settings.label_studio_url:
        return urljoin(f"{settings.label_studio_url}/", raw_url.lstrip("/"))
    return raw_url


async def fetch_image_bytes(
    client: httpx.AsyncClient,
    raw_url: str,
    auth_header: str | None = None,
) -> bytes:
    image_url = resolve_image_url(raw_url)
    headers: dict[str, str] = {}
    if settings.label_studio_api_token:
        headers["Authorization"] = f"Token {settings.label_studio_api_token}"
    elif auth_header:
        headers["Authorization"] = auth_header

    response = await client.get(image_url, headers=headers, timeout=settings.llm_timeout_sec)
    response.raise_for_status()
    return response.content

