from __future__ import annotations

from urllib.parse import urlparse

from fastapi import Request
from fastapi.responses import JSONResponse

MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _extract_origin(url: str) -> str:
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return ""
    return f"{parsed.scheme}://{parsed.netloc}"


def validate_host_and_origin(
    request: Request,
    allowed_hosts: list[str],
    allowed_origins: list[str],
) -> JSONResponse | None:
    """Enforce ADR-002 loopback host and cross-site Origin/Referer guard."""
    raw_host = request.headers.get("host", "")
    hostname = raw_host.split(":", 1)[0].strip().lower()
    if hostname and hostname not in {h.lower() for h in allowed_hosts}:
        return JSONResponse(
            status_code=403,
            content={
                "error": {
                    "code": "HOST_FORBIDDEN",
                    "message": "Non-loopback Host header rejected.",
                }
            },
        )

    if request.method in MUTATING_METHODS:
        origin = request.headers.get("origin")
        if origin is not None:
            if origin not in allowed_origins:
                return JSONResponse(
                    status_code=403,
                    content={
                        "error": {
                            "code": "ORIGIN_FORBIDDEN",
                            "message": "Cross-origin mutating request rejected by loopback guard.",
                        }
                    },
                )
        else:
            referer = request.headers.get("referer")
            if referer is not None and _extract_origin(referer) not in allowed_origins:
                return JSONResponse(
                    status_code=403,
                    content={
                        "error": {
                            "code": "ORIGIN_FORBIDDEN",
                            "message": "Untrusted Referer on mutating request rejected.",
                        }
                    },
                )
    return None
