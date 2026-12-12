"""The answer contract every model must fill in."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["go", "no_go"]
    zone_id: str | None = Field(default=None, description="Evidence candidate id the trip goes to (go only).")
    target_lat: float | None = None
    target_lon: float | None = None
    species: list[str] = Field(default_factory=list)
    gear: list[str] = Field(default_factory=list)
    distance_one_way_nm: float | None = None
    fuel_required_l: float | None = None
    steps: list[str] = Field(min_length=1, description="Instructions for the fisher, in order.")
    reasons: list[str] = Field(default_factory=list, description="Evidence blocker codes justifying a no_go.")
    caveats: list[str] = Field(default_factory=list, description="Limits of the advice the fisher must know.")
