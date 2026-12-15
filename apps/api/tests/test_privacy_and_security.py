from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings


def test_non_loopback_api_host_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(API_HOST="0.0.0.0")


def test_tst_priv_004_origin_and_host_guard(client: TestClient) -> None:
    # Untrusted cross-origin mutating request -> 403 ORIGIN_FORBIDDEN
    r_bad_origin = client.post(
        "/api/v1/projects",
        headers={"Origin": "https://evil.example"},
        json={"title": "Blocked", "topic_tag": "sec", "primary_language": "en"},
    )
    assert r_bad_origin.status_code == 403
    assert r_bad_origin.json()["error"]["code"] == "ORIGIN_FORBIDDEN"

    # Untrusted Referer without Origin -> 403 ORIGIN_FORBIDDEN
    r_bad_ref = client.post(
        "/api/v1/projects",
        headers={"Referer": "https://evil.example/attack.html"},
        json={"title": "Blocked", "topic_tag": "sec", "primary_language": "en"},
    )
    assert r_bad_ref.status_code == 403
    assert r_bad_ref.json()["error"]["code"] == "ORIGIN_FORBIDDEN"

    # Non-loopback Host header -> 403 HOST_FORBIDDEN
    r_bad_host = client.get("/api/v1/health", headers={"Host": "attacker.local:8000"})
    assert r_bad_host.status_code == 403
    assert r_bad_host.json()["error"]["code"] == "HOST_FORBIDDEN"

    # Trusted local Origin succeeds
    r_ok = client.post(
        "/api/v1/projects",
        headers={"Origin": "http://127.0.0.1:3001"},
        json={"title": "Allowed Local", "topic_tag": "sec", "primary_language": "en"},
    )
    assert r_ok.status_code == 201
    proj = r_ok.json()

    # Delete without confirmation header -> 403 CONFIRMATION_REQUIRED
    r_del_no_confirm = client.delete(
        f"/api/v1/projects/{proj['id']}",
        headers={"Origin": "http://127.0.0.1:3001"},
    )
    assert r_del_no_confirm.status_code == 403
    assert r_del_no_confirm.json()["error"]["code"] == "CONFIRMATION_REQUIRED"
