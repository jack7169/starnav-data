"""Expected TEME positions, from the Python propagator, for the satellite.js contract test."""
from sgp4.api import Satrec

MINUTES = [0, 720]


def expected_positions(entries: list[dict]) -> dict:
    positions = {}
    for entry in entries:
        sat = Satrec.twoline2rv(entry["line1"], entry["line2"])
        points = []
        for minutes in MINUTES:
            err, r, _ = sat.sgp4_tsince(minutes)
            if err != 0:
                raise ValueError(f"{entry['name']}: propagation error {err} at {minutes} min")
            points.append([round(c, 4) for c in r])
        positions[entry["name"]] = points
    return {"minutes": list(MINUTES), "positions": positions}
