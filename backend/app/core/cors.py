from urllib.parse import urlsplit

from app.core.config import Settings


def normalize_origin(value: object) -> str | None:
    raw = str(value or "").strip().rstrip("/")
    if not raw:
        return None
    parsed = urlsplit(raw)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return raw


def cors_origins_from_settings(settings: Settings) -> list[str]:
    additional_origins = str(settings.cors_allowed_origins or "").split(",")
    origins = {
        origin
        for origin in (
            normalize_origin(settings.frontend_origin),
            normalize_origin(settings.frontend_app_url),
            *(normalize_origin(value) for value in additional_origins),
        )
        if origin
    }

    for origin in tuple(origins):
        if "127.0.0.1" in origin:
            origins.add(origin.replace("127.0.0.1", "localhost"))
        elif "localhost" in origin:
            origins.add(origin.replace("localhost", "127.0.0.1"))

    return sorted(origins)


def validate_production_cors(settings: Settings, origins: set[str]) -> None:
    if settings.app_env != "production":
        return
    if "*" in origins:
        raise RuntimeError(
            "CORS wildcard origins are not allowed in production with credentialed sessions."
        )
    trusted_https_origins = {
        origin
        for origin in origins
        if (parsed := urlsplit(origin)).scheme == "https"
        and parsed.hostname not in {None, "localhost", "127.0.0.1"}
    }
    if not trusted_https_origins:
        raise RuntimeError(
            "Production CORS requires at least one trusted HTTPS frontend origin."
        )


def cors_headers_for_origin(settings: Settings, origin: str | None) -> dict[str, str]:
    headers = {"Vary": "Origin"}
    if not origin or origin not in cors_origins_from_settings(settings):
        return headers
    headers.update({
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Credentials": "true",
    })
    return headers
