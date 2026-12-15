from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.schemas.edit import EditVersionOut


class MediaIngestRequest(BaseModel):
    local_path: str
    media_storage_mode: Literal["reference_readonly", "managed_copy"] = "reference_readonly"
    allow_duplicate: bool = False


class MediaIngestResponse(BaseModel):
    edit_version: EditVersionOut
    duplicate_detected: bool
    matching_edit_ids: list[UUID]
