"""The GNSS element list (GPS, GLONASS, Galileo, BeiDou) from CelesTrak's CSV groups."""
from pipeline.celestrak import entries_from_csv
from pipeline.config import GNSS_GROUPS
from pipeline.tleformat import parse_catnum


def entries(texts: dict[str, str]) -> list[dict]:
    """Every group's entries in GNSS_GROUPS order, each with its constellation and catalogue number.
    `texts` maps each CelesTrak group name to its CSV."""
    out = []
    for group, constellation in GNSS_GROUPS:
        for e in entries_from_csv(texts[group], f"GNSS {group}"):
            out.append({**e, "constellation": constellation, "norad_id": parse_catnum(e["line1"][2:7])})
    return out
