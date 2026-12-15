from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

GoalType = Literal["follower_growth", "retention_depth", "share_reach"]
LanguageCode = Literal["en", "hi", "hinglish"]


class CreatorProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    display_name: str
    primary_goal: GoalType
    weekly_budget_hours: float = Field(gt=0)
    preferred_languages: list[LanguageCode]
    is_demo_workspace: bool
    created_at: datetime
    updated_at: datetime


class CreatorProfileUpdate(BaseModel):
    display_name: str = Field(default="Creator", min_length=1, max_length=120)
    primary_goal: GoalType
    weekly_budget_hours: float = Field(gt=0, le=168)
    preferred_languages: list[LanguageCode] = Field(min_length=1)
