"""A receipt records one checked quantity: what the engine said, what an independent engine said, and the verdict."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any

AGREE = "agree"
DISAGREE = "disagree"
UNAVAILABLE = "unavailable"


def inputs_hash(inputs: dict[str, Any]) -> str:
    raw = json.dumps(inputs, sort_keys=True, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(raw).hexdigest()[:16]


@dataclass
class Reading:
    engine: str
    version: str
    value: Any


@dataclass
class Receipt:
    id: str  # e.g. "distance:tuna-1"
    quantity: str
    unit: str
    primary: Reading
    secondary: Reading | None
    tolerance: str  # human readable, e.g. "0.7 % or 0.1 nm"
    difference: float | None
    status: str
    inputs_sha: str
    note: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def compare(value: float, other: float, abs_tol: float, rel_tol: float) -> tuple[float, str]:
    diff = abs(value - other)
    return round(diff, 4), AGREE if diff <= max(abs_tol, rel_tol * abs(other)) else DISAGREE
