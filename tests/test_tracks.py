from datetime import datetime, timedelta
from pathlib import Path

from pipeline import config
from pipeline.config import UTC
from pipeline.model import CatalogueRow, ElementSet
from pipeline.tracks import (Lineages, assign_ids, classify, is_placeholder, is_published,
                             left_shell, merge_candidate, status_at, track_name)
from tests.conftest import USA354, make_set

FIX = Path(__file__).parent / "fixtures" / "classfd_sample.tle"
NOW = datetime(2026, 12, 1, tzinfo=UTC)
D = timedelta(days=1)


def fixture_sets():
    lines = FIX.read_text().splitlines()
    out = {}
    for i in range(0, len(lines), 3):
        name, l1, l2 = lines[i:i + 3]
        label = l1[2:7].strip()
        out[label] = ElementSet(label, name, l1, l2, NOW)
    return out


def test_ids():
    fx = fixture_sets()
    sets = [fx["59814"], fx["A0658"],
            ElementSet("99238", "StarSh train", fx["99238"].line1, fx["99238"].line2, NOW - D),
            ElementSet("99275", "StarSh", fx["99275"].line1, fx["99275"].line2, NOW)]
    assert assign_ids(sets) == {"59814": 59814, "A0658": 100658, "99238": 80001, "99275": 80002}
    assert is_placeholder("99238") and not is_placeholder("59814") and not is_placeholder("A0658")


def test_names():
    fx = fixture_sets()
    usa = ElementSet("59814", "USA 354 StarSh", *USA354, NOW)
    assert track_name(usa, 59814) == "STARSHIELD USA 354"
    assert track_name(fx["99238"], 80001) == "STARSHIELD UNID 80001"
    assert track_name(fx["99275"], 80002) == "STARSHIELD UNID 80002"


def test_classify():
    fx = fixture_sets()
    assert classify(ElementSet("59814", "x", *USA354, NOW)) == "operational"
    assert classify(fx["99238"]) == "low"
    assert classify(make_set("99001", epoch=NOW, first_seen=NOW, inclination=80.0)) == "low"


def test_merge_candidate():
    a = make_set("99005", epoch=NOW - 2 * D, first_seen=NOW)
    b = make_set("62163", epoch=NOW - 2 * D, first_seen=NOW)
    assert merge_candidate(a, b, NOW) and merge_candidate(b, a, NOW)
    assert merge_candidate(a, make_set("99037", epoch=NOW - 2 * D, first_seen=NOW), NOW)
    shifted = make_set("62163", epoch=NOW - 2 * D, first_seen=NOW, dmean_anomaly_deg=0.5)
    assert not merge_candidate(a, shifted, NOW)
    old = make_set("62163", epoch=NOW - 130 * D, first_seen=NOW)
    assert not merge_candidate(a, old, NOW)
    low = make_set("62163", epoch=NOW - 2 * D, first_seen=NOW, mean_motion=15.4)
    assert not merge_candidate(a, low, NOW)
    # two catalogued numbers are two satellites, even with identical elements
    twin = make_set("62164", epoch=NOW - 2 * D, first_seen=NOW)
    assert not merge_candidate(b, twin, NOW)
    assert not merge_candidate(b, make_set("A0658", epoch=NOW - 2 * D, first_seen=NOW), NOW)


def test_union_survivor():
    ids = {"99005": 80001, "99037": 80002, "99069": 80003, "62163": 62163}
    old = make_set("62163", epoch=NOW - 3 * D, first_seen=NOW)
    ph = make_set("99005", epoch=NOW, first_seen=NOW)
    ph2 = make_set("99037", epoch=NOW - D, first_seen=NOW)
    ph3 = make_set("99069", epoch=NOW - 2 * D, first_seen=NOW)
    newest = {"62163": old, "99005": ph, "99037": ph2, "99069": ph3}
    lin = Lineages(ids)
    # two placeholders: the newer elements survive
    assert lin.union("99069", "99037", NOW, newest) == "99037"
    # a catalogued label survives a placeholder, even one with newer elements
    assert lin.union("99005", "62163", NOW, newest) == "62163"
    assert lin.find("99005") == "62163"
    assert lin.labels("62163") == ["62163", "99005"]
    assert lin.merged_by("99005", NOW) and not lin.merged_by("62163", NOW)
    # a lineage of placeholders joins the catalogued one
    assert lin.union("99069", "62163", NOW, newest) == "62163"
    assert lin.find("99069") == lin.find("99037") == "62163"
    assert lin.labels("62163") == ["62163", "99005", "99037", "99069"]


def test_status_rules():
    first = datetime(2026, 7, 9, tzinfo=UTC)
    assert status_at(NOW - 100 * D, first, False, False, NOW) == "stale"
    assert status_at(NOW - 250 * D, first, False, False, NOW) == "retired"
    assert status_at(NOW - 10 * D, first, False, False, NOW) == "active"
    now = datetime(2026, 7, 19, tzinfo=UTC)
    assert status_at(datetime(2026, 2, 9, tzinfo=UTC), first, False, False, now) == "tentative"
    # exactly first_seen - TENTATIVE_AGE is not tentative (it is 130 days old, so stale)
    assert status_at(first - config.TENTATIVE_AGE, first, False, False, now) == "stale"
    assert status_at(NOW - D, first, True, False, NOW) == "retired"
    assert status_at(NOW - D, first, False, True, NOW) == "retired"


def test_left_shell():
    t = datetime(2026, 1, 1, tzinfo=UTC)
    inside = CatalogueRow(1, "x", 96.2, 70.0, None, t)
    outside = CatalogueRow(1, "x", 90.0, 53.0, None, t + D)
    inside_later = CatalogueRow(1, "x", 96.2, 70.0, None, t + 2 * D)
    assert left_shell([inside, outside])
    assert not left_shell([outside, inside_later])
    assert not left_shell([inside])
    unknown = CatalogueRow(1, "x", None, 70.0, None, t + D)
    assert not left_shell([inside, unknown])
    assert left_shell([inside, unknown, CatalogueRow(1, "x", 90.0, 53.0, None, t + 2 * D)])


def test_future_epoch_and_class_change():
    future = NOW + timedelta(hours=2)
    assert status_at(future, NOW - 30 * D, False, False, NOW) == "active"
    es = make_set("99001", epoch=NOW, first_seen=NOW, mean_motion=15.40)
    assert classify(es) == "low"


def test_low_publish_window():
    assert is_published("active", "low", NOW - 9 * D, NOW, True)
    assert not is_published("active", "low", NOW - 11 * D, NOW, True)
    assert not is_published("active", "low", NOW - D, NOW, False)
    assert is_published("stale", "operational", NOW - 100 * D, NOW, False)
    assert not is_published("retired", "operational", NOW, NOW, True)
    assert not is_published("tentative", "operational", NOW, NOW, True)
