"""Comunicación con la API Builder."""

import httpx
from fastapi import HTTPException, status

from .config import get_settings

# Las pruebas lo reemplazan para simular el Builder.
transport: httpx.BaseTransport | None = None


def request(method: str, path: str, timeout: float = 15, **kwargs) -> httpx.Response:
    settings = get_settings()
    try:
        with httpx.Client(
            base_url=settings.builder_url,
            headers={"X-Builder-Key": settings.builder_key},
            timeout=timeout,
            transport=transport,
        ) as client:
            return client.request(method, path, **kwargs)
    except httpx.TimeoutException:
        raise HTTPException(status.HTTP_504_GATEWAY_TIMEOUT, "El Builder tardó demasiado en responder") from None
    except httpx.HTTPError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "No se pudo conectar con el Builder") from None


def call(method: str, path: str, timeout: float = 15, **kwargs) -> dict:
    """Como request, pero devuelve el JSON y traduce los errores del Builder."""
    response = request(method, path, timeout, **kwargs)
    if response.is_success:
        return response.json()
    try:
        detail = response.json()["detail"]
    except (ValueError, KeyError, TypeError):
        detail = None
    if response.status_code in (404, 409, 422) and isinstance(detail, str):
        raise HTTPException(response.status_code, detail)
    raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"El Builder respondió con un error ({response.status_code})")
