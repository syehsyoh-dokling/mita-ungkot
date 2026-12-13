"""Request and response models for the public REST API."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field, field_validator

Lang = Literal["id", "en"]


class Position(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Vessel(BaseModel):
    """Inline vessel profile (use a profile id string in ``AdviceRequest.vessel`` for the defaults)."""

    speed_kn: float = Field(gt=0, le=40)
    cruise_lph: float = Field(gt=0, le=2000)
    idle_lph: float = Field(ge=0, le=500)
    tank_l: float = Field(gt=0, le=50000)
    reserve_frac: float = Field(ge=0, le=1)
    max_wave_m: float = Field(gt=0, le=15)
    max_wind_ms: float = Field(gt=0, le=60)
    draft_m: float = Field(default=1.5, gt=0, le=10)
    gears: list[str] = Field(min_length=1)


class BoatSpecs(BaseModel):
    """The fisher's own figures on top of a vessel profile. Wave and wind limits can only be lowered."""

    speed_kn: float | None = Field(default=None, gt=0, le=40)
    cruise_lph: float | None = Field(default=None, gt=0, le=2000)
    tank_l: float | None = Field(default=None, gt=0, le=50000)
    max_wave_m: float | None = Field(default=None, gt=0, le=15)
    max_wind_ms: float | None = Field(default=None, gt=0, le=60)


class AdviceRequest(BaseModel):
    origin: Position
    vessel: Annotated[str, Field(max_length=60)] | Vessel = "perahu_5gt"
    boat: BoatSpecs | None = None
    fuel_l: float | None = Field(default=None, ge=0, le=50000, description="Fuel aboard now; a full tank is assumed when omitted.")
    gears: list[Annotated[str, Field(max_length=60)]] | None = Field(default=None, max_length=12)
    species: list[Annotated[str, Field(max_length=60)]] | None = Field(default=None, max_length=30)
    depart_time: datetime | None = None
    depart_candidates: list[datetime] | None = Field(
        default=None, max_length=8, description="Let the engine pick the departure time: the best of these by zones, waves and wind."
    )
    fishing_hours: float = Field(default=4.0, ge=0, le=24)
    radius_km: float = Field(default=100.0, ge=5, le=500, description="Only zones within this distance of the origin are considered.")
    stops: int = Field(default=1, ge=1, le=5, description="How many fishing zones to visit in one trip.")
    pack: str | None = Field(default=None, description="Pack folder name; defaults to the configured pack.")
    lang: Lang = "id"
    as_of: datetime | None = Field(default=None, description="Evaluate as if now were this instant (testing).")

    @field_validator("as_of")
    @classmethod
    def _test_clock(cls, value: datetime | None) -> datetime | None:
        # moving the clock would switch off the data-age, warning and cyclone checks, so a public server ignores it
        from ..config import get_settings

        if value is None or not get_settings().allow_as_of:
            return None
        return value if value.tzinfo else value.replace(tzinfo=UTC)

    @field_validator("depart_time")
    @classmethod
    def _aware_depart(cls, value: datetime | None) -> datetime | None:
        return value if value is None or value.tzinfo else value.replace(tzinfo=UTC)  # a time without a zone is UTC

    @field_validator("depart_candidates")
    @classmethod
    def _aware_candidates(cls, value: list[datetime] | None) -> list[datetime] | None:
        return value if value is None else [v if v.tzinfo else v.replace(tzinfo=UTC) for v in value]

    def engine_request(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "origin": self.origin.model_dump(),
            "vessel": self.vessel if isinstance(self.vessel, str) else self.vessel.model_dump(),
            "fishing_hours": self.fishing_hours,
            "radius_km": self.radius_km,
            "stops": self.stops,
        }
        if self.boat:
            out["boat"] = self.boat.model_dump(exclude_none=True)
        if self.fuel_l is not None:
            out["fuel_l"] = self.fuel_l
        if self.gears:
            out["gears"] = self.gears
        if self.species:
            out["species"] = self.species
        if self.depart_time:
            out["depart_time"] = self.depart_time.isoformat()
        return out


class TripPoint(Position):
    species: list[str] = Field(default_factory=list, max_length=20)


class TripPlanRequest(BaseModel):
    trip: AdviceRequest
    points: list[TripPoint] = Field(min_length=1, max_length=5)
    optimize: bool = Field(default=True, description="Put the points in the shortest round-trip order.")


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=300)
    trip: AdviceRequest


class RouteRequest(BaseModel):
    start: Position
    goal: Position
    draft_m: float = Field(default=1.5, gt=0, le=10)
    pack: str | None = None


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Registration(Credentials):
    name: str = Field(min_length=1, max_length=80)
    country: str = Field(default="ID", min_length=2, max_length=2)

    @field_validator("name")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    name: str
    role: str = "enduser"
    country: str | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut


class MissionIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    request: AdviceRequest


class PackageHave(BaseModel):
    basemap_sha256: str | None = Field(default=None, max_length=64)


class MissionPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    request: AdviceRequest | None = None


class MissionOut(BaseModel):
    id: str
    name: str
    pack: str
    request: dict[str, Any]
    outcome: dict[str, Any] | None
    package_sha256: str | None
    created_at: datetime
    updated_at: datetime


class TripEvent(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    kind: Literal["catch", "arrival", "note", "departure", "return"]
    recorded_at: datetime
    mission_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)

    @field_validator("payload")
    @classmethod
    def _small(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(str(value)) > 8000:
            raise ValueError("payload too large")
        return value


class TripBatch(BaseModel):
    logs: list[TripEvent] = Field(max_length=200)


class WarningIn(BaseModel):
    """An official warning to apply to a pack's region, with explicit validity."""

    pack: str | None = None
    severity: Literal["advisory", "warning", "danger"] = "warning"
    valid_from: AwareDatetime
    valid_until: AwareDatetime
    text: str = Field(min_length=3, max_length=1000)
    source_url: str = Field(min_length=8, max_length=500)
    issuer: str = Field(default="BMKG", max_length=60)

    @field_validator("valid_until")
    @classmethod
    def _order(cls, value: datetime, info: Any) -> datetime:
        start = info.data.get("valid_from")
        if start and value <= start:
            raise ValueError("valid_until must be after valid_from")
        return value
