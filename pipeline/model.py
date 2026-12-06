"""Shared frozen dataclasses."""
import hashlib
from dataclasses import dataclass
from datetime import date, datetime

from sgp4.api import Satrec

from pipeline.tleformat import tle_epoch


@dataclass(frozen=True)
class ElementSet:
    label: str
    name: str
    line1: str
    line2: str
    first_seen: datetime

    @property
    def set_id(self) -> str:
        return hashlib.sha256((self.line1 + "\n" + self.line2).encode()).hexdigest()[:12]

    @property
    def epoch(self) -> datetime:
        return tle_epoch(self.line1)

    @property
    def mean_motion(self) -> float:
        return float(self.line2[52:63])

    @property
    def inclination_deg(self) -> float:
        return float(self.line2[8:16])

    @property
    def intl(self) -> str:
        return self.line1[9:17].strip()

    @property
    def drag_free(self) -> bool:
        s = self.satrec()
        return s.ndot == 0 and s.nddot == 0 and s.bstar == 0

    def satrec(self) -> Satrec:
        return Satrec.twoline2rv(self.line1, self.line2)


@dataclass(frozen=True)
class RawSighting:
    line: str
    posted: datetime
    msg: str


@dataclass(frozen=True)
class Sighting:
    label: str
    station: str
    obs_time: datetime
    ra_deg: float
    dec_deg: float
    posted: datetime
    line: str


@dataclass(frozen=True)
class Pass:
    id: str
    label: str
    station: str
    start: datetime
    end: datetime
    posted: datetime
    sightings: tuple[Sighting, ...]


@dataclass(frozen=True)
class Reduction:
    dt_s: float
    xt_km: float
    range_km: float
    scatter_s: float
    n: int


@dataclass(frozen=True)
class CatalogueRow:
    norad: int
    name: str
    period_min: float | None
    inclination_deg: float | None
    decay: date | None
    seen: datetime


@dataclass(frozen=True)
class Station:
    code: str
    lat_deg: float
    lon_deg: float
    height_m: float
