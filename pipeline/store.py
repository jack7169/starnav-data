"""Append-only raw-input stores: sighting lines and fetch cursors."""
from datetime import date
from pathlib import Path

from pipeline.config import UTC
from pipeline.jsonio import iso, parse_iso, read_json, read_jsonl, write_json, write_jsonl
from pipeline.model import CatalogueRow, ElementSet, RawSighting


class SightingStore:
    def __init__(self, state_dir: Path):
        self.dir = Path(state_dir) / "sightings"
        self._months: dict[str, dict[str, RawSighting]] = {}
        self._dirty: set[str] = set()
        if self.dir.exists():
            for f in sorted(self.dir.glob("*.jsonl")):
                rows = {r["line"]: RawSighting(r["line"], parse_iso(r["posted"]), r["msg"])
                        for r in read_jsonl(f)}
                self._months[f.stem] = rows

    @staticmethod
    def _month(line: str) -> str:
        return f"{line[23:27]}-{line[27:29]}"

    def add(self, raw: RawSighting) -> bool:
        month = self._month(raw.line)
        rows = self._months.setdefault(month, {})
        if raw.line in rows:
            return False
        rows[raw.line] = raw
        self._dirty.add(month)
        return True

    def all(self) -> list[RawSighting]:
        out = [r for m in sorted(self._months) for r in self._months[m].values()]
        return sorted(out, key=lambda r: (r.line[23:40], r.line))

    def save(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        for month in sorted(self._dirty):
            rows = sorted(self._months[month].values(), key=lambda r: (r.line[23:40], r.line))
            write_jsonl(self.dir / f"{month}.jsonl",
                        [{"line": r.line, "msg": r.msg, "posted": iso(r.posted)} for r in rows])
        self._dirty.clear()


class Sources:
    def __init__(self, state_dir: Path):
        self.path = Path(state_dir) / "sources.json"
        data = read_json(self.path, {})
        self._sources: dict[str, dict] = data.get("sources", {})
        self._seen: dict[str, list[int]] = data.get("seen", {})

    def get(self, name: str) -> dict:
        return dict(self._sources.get(name, {}))

    def mark_attempt(self, name: str, now) -> None:
        self._sources.setdefault(name, {})["last_attempt"] = iso(now.astimezone(UTC))

    def mark_ok(self, name: str, now, **fields) -> None:
        entry = self._sources.setdefault(name, {})
        entry["last_attempt"] = entry["last_ok"] = iso(now.astimezone(UTC))
        entry.update(fields)

    def seen(self, month: str) -> set[int]:
        return set(self._seen.get(month, []))

    def add_seen(self, month: str, n: int) -> None:
        self._seen[month] = sorted(set(self._seen.get(month, [])) | {n})

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_json(self.path, {"seen": self._seen, "sources": self._sources})


class SetStore:
    """Every distinct Starshield element set ever seen, with when it was first seen."""

    def __init__(self, state_dir: Path):
        self.path = Path(state_dir) / "mccants" / "sets.jsonl"
        self._sets: dict[tuple[str, str, str], ElementSet] = {}
        for r in read_jsonl(self.path):
            es = ElementSet(r["label"], r["name"], r["line1"], r["line2"], parse_iso(r["first_seen"]))
            self._sets[(es.label, es.line1, es.line2)] = es
        self._dirty = False

    def add(self, es: ElementSet) -> bool:
        key = (es.label, es.line1, es.line2)
        if key in self._sets:
            return False
        self._sets[key] = es
        self._dirty = True
        return True

    def all(self) -> list[ElementSet]:
        return sorted(self._sets.values(), key=lambda s: (s.first_seen, s.label, s.set_id))

    def save(self) -> None:
        if not self._dirty:
            return
        self._dirty = False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_jsonl(self.path, [{"first_seen": iso(s.first_seen), "label": s.label, "line1": s.line1,
                                 "line2": s.line2, "name": s.name} for s in self.all()])


class CatalogueStore:
    """SATCAT rows for Starshield satellites; a new row is kept only when a value changed."""

    def __init__(self, state_dir: Path):
        self.path = Path(state_dir) / "catalogue" / "satcat.jsonl"
        self._rows: list[CatalogueRow] = []
        for r in read_jsonl(self.path):
            self._rows.append(CatalogueRow(
                r["norad"], r["name"], r["period"], r["inclination"],
                date.fromisoformat(r["decay"]) if r["decay"] else None, parse_iso(r["seen"])))
        self._dirty = False

    @staticmethod
    def _values(row: CatalogueRow):
        return (row.norad, row.name, row.period_min, row.inclination_deg, row.decay)

    def add(self, row: CatalogueRow) -> bool:
        history = [r for r in self._rows if r.norad == row.norad]
        if history and self._values(max(history, key=lambda r: r.seen)) == self._values(row):
            return False
        self._rows.append(row)
        self._dirty = True
        return True

    def all(self) -> list[CatalogueRow]:
        return sorted(self._rows, key=lambda r: (r.norad, r.seen))

    def save(self) -> None:
        if not self._dirty:
            return
        self._dirty = False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_jsonl(self.path, [{"decay": r.decay.isoformat() if r.decay else None,
                                 "inclination": r.inclination_deg, "name": r.name, "norad": r.norad,
                                 "period": r.period_min, "seen": iso(r.seen)} for r in self.all()])
