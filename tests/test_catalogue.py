from datetime import date, datetime, timedelta

import pytest

from pipeline import catalogue
from pipeline.config import CELESTRAK_SATCAT_CSV, UTC
from pipeline.fetch import Fetched, FetchError, SourceFormatError
from pipeline.jsonio import iso
from pipeline.model import ElementSet
from pipeline.store import CatalogueStore, SetStore, Sources

NOW = datetime(2026, 12, 5, 12, tzinfo=UTC)
HEADER = "OBJECT_NAME,OBJECT_ID,NORAD_CAT_ID,OBJECT_TYPE,OPS_STATUS_CODE,OWNER,LAUNCH_DATE,LAUNCH_SITE,DECAY_DATE,PERIOD,INCLINATION,APOGEE,PERIGEE,RCS,DATA_STATUS_CODE,ORBIT_CENTER,ORBIT_TYPE\n"


def csv(*rows):
    return HEADER + "".join(rows)


R1 = "USA 354,2024-096A,59814,PAY,+,US,2024-06-01,AFETR,,94.92,70.01,500,490,,,EA,ORB\n"
R1B = "USA 354,2024-096A,59814,PAY,+,US,2024-06-01,AFETR,,96.21,70.01,500,490,,,EA,ORB\n"
R2 = "OTHER,2020-001A,11111,PAY,+,US,2020-01-01,AFETR,,100.0,50.0,500,490,,,EA,ORB\n"
R3 = "OLD,2024-097A,59815,PAY,D,US,2024-06-01,AFETR,2025-03-04,,,,,,,EA,ORB\n"


def test_rows_only_for_wanted_numbers():
    rows = catalogue.rows_from_csv(csv(R1, R2), {59814}, NOW)
    assert [(r.norad, r.name, r.period_min, r.inclination_deg, r.decay) for r in rows] == \
        [(59814, "USA 354", 94.92, 70.01, None)]
    assert rows[0].seen == NOW


def test_unchanged_row_not_readded_and_changed_row_added(tmp_path):
    store = CatalogueStore(tmp_path)
    first = catalogue.rows_from_csv(csv(R1), {59814}, NOW)[0]
    assert store.add(first)
    again = catalogue.rows_from_csv(csv(R1), {59814}, NOW + timedelta(days=1))[0]
    assert not store.add(again)
    changed = catalogue.rows_from_csv(csv(R1B), {59814}, NOW + timedelta(days=2))[0]
    assert store.add(changed)
    assert [r.period_min for r in store.all()] == [94.92, 96.21]
    store.save()
    assert [r.period_min for r in CatalogueStore(tmp_path).all()] == [94.92, 96.21]


def test_decay_date_parsed():
    r = catalogue.rows_from_csv(csv(R3), {59815}, NOW)[0]
    assert r.decay == date(2025, 3, 4)
    assert r.period_min is None and r.inclination_deg is None


def test_truncated_csv_rejected():
    with pytest.raises(SourceFormatError):
        catalogue.rows_from_csv("OBJECT_NAME,OBJECT_ID\n", {59814}, NOW)


@pytest.mark.parametrize("old, new", [(",94.92,", ",94.92 min,"), (",70.01,", ",seventy,"),
                                      (",AFETR,,", ",AFETR,2025/03/04,")])
def test_unreadable_value_in_a_wanted_row_rejected(old, new):
    bad = R1.replace(old, new, 1)
    with pytest.raises(SourceFormatError):
        catalogue.rows_from_csv(csv(bad, R2), {59814}, NOW)
    # the same damage in a row nobody wants is ignored
    assert catalogue.rows_from_csv(csv(R1, R2.replace("59814", "x").replace(",100.0,", ",bad,")),
                                   {59814}, NOW)[0].norad == 59814
    assert catalogue.rows_from_csv(csv(bad.replace("59814", "59816"), R1), {59814}, NOW)[0].norad == 59814


def test_unreadable_value_stores_nothing_and_keeps_cursor(tmp_path):
    sets = _sets(tmp_path)
    bad = R1B.replace(",70.01,", ",seventy,", 1)
    f = FakeFetcher([Fetched(200, csv(R1).encode(), '"s1"', None),
                     Fetched(200, csv(bad).encode(), '"s2"', None)])
    cat, src = CatalogueStore(tmp_path), Sources(tmp_path)
    assert catalogue.collect(f, cat, sets, src, NOW) == 1
    cat.save()
    path = tmp_path / "catalogue" / "satcat.jsonl"
    before = path.read_bytes()
    assert catalogue.collect(f, cat, sets, src, NOW + timedelta(hours=21)) == 0
    cat.save()
    assert path.read_bytes() == before
    assert src.get("satcat")["last_ok"] == iso(NOW) and src.get("satcat")["etag"] == '"s1"'


class FakeFetcher:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.validators = []

    def get(self, url, *, max_bytes, etag=None, last_modified=None, headers=None):
        self.calls.append(url)
        self.validators.append((etag, last_modified))
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def _sets(tmp_path):
    sets = SetStore(tmp_path)
    for label in ("59814", "99238", "A0658"):
        n = {"59814": 59814, "99238": 99238, "A0658": 100658}[label]
        sets.add(ElementSet(label, "StarSh", f"1 {label}U", f"2 {label} {n}", NOW))
    return sets


def test_collect_wanted_numbers_refresh_and_failure(tmp_path):
    sets = _sets(tmp_path)
    a0658 = "STARSH,2026-206A,100658,PAY,+,US,2026-01-01,AFETR,,96.0,70.0,500,490,,,EA,ORB\n"
    f = FakeFetcher([Fetched(200, csv(R1, R2, a0658).encode(), None, None),
                     FetchError("down")])
    cat, src = CatalogueStore(tmp_path), Sources(tmp_path)
    assert catalogue.collect(f, cat, sets, src, NOW) == 2
    assert sorted(r.norad for r in cat.all()) == [59814, 100658]
    assert f.calls == [CELESTRAK_SATCAT_CSV]
    # within the refresh window: no request
    assert catalogue.collect(f, cat, sets, src, NOW + timedelta(hours=2)) == 0
    assert len(f.calls) == 1
    # after the window, a failure keeps last_ok
    assert catalogue.collect(f, cat, sets, src, NOW + timedelta(hours=21)) == 0
    assert src.get("satcat")["last_ok"] == iso(NOW)


def test_failed_attempt_not_retried_within_the_refresh_window(tmp_path):
    sets = _sets(tmp_path)
    f = FakeFetcher([FetchError("down"), Fetched(200, csv(R1).encode(), None, None)])
    cat, src = CatalogueStore(tmp_path), Sources(tmp_path)
    assert catalogue.collect(f, cat, sets, src, NOW) == 0
    assert "last_ok" not in src.get("satcat")
    assert catalogue.collect(f, cat, sets, src, NOW + timedelta(hours=19)) == 0
    assert len(f.calls) == 1                                 # gated on the failed attempt
    assert catalogue.collect(f, cat, sets, src, NOW + timedelta(hours=20)) == 1
    assert len(f.calls) == 2 and src.get("satcat")["last_ok"] == iso(NOW + timedelta(hours=20))


def test_not_modified_stores_nothing_and_marks_ok(tmp_path):
    sets = _sets(tmp_path)
    lm = "Fri, 04 Dec 2026 00:00:00 GMT"
    f = FakeFetcher([Fetched(200, csv(R1).encode(), '"s1"', lm), Fetched(304, None, '"s1"', lm)])
    cat, src = CatalogueStore(tmp_path), Sources(tmp_path)
    assert catalogue.collect(f, cat, sets, src, NOW) == 1
    cat.save()
    path = tmp_path / "catalogue" / "satcat.jsonl"
    before = path.read_bytes()
    later = NOW + timedelta(hours=21)
    assert catalogue.collect(f, cat, sets, src, later) == 0
    cat.save()
    assert f.validators == [(None, None), ('"s1"', lm)]    # the second request is conditional
    assert path.read_bytes() == before
    assert src.get("satcat")["last_ok"] == iso(later)
    assert (src.get("satcat")["etag"], src.get("satcat")["last_modified"]) == ('"s1"', lm)
