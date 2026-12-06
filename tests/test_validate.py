import pytest

from pipeline.config import UTC

from pipeline.tleformat import checksum
from pipeline.validate import ValidationError, check_count, check_lines
from datetime import datetime, timedelta

from tests.conftest import SL100001, SL1048, SL30235, USA354

EPOCH_1048 = datetime(2026, 11, 29, 0, 0, 2, tzinfo=UTC)
STAMP_30235 = datetime(2026, 11, 29, 4, 21, 39, tzinfo=UTC)
EPOCH_30235 = datetime(2026, 11, 27, 12, 28, 39, tzinfo=UTC)
NOW = datetime(2026, 12, 5, 18, tzinfo=UTC)


def test_valid_lines_pass():
    entry = {"name": "a", "line1": SL100001[0], "line2": SL100001[1]}
    assert check_lines([entry], NOW) == ([entry], [])


def test_propagation_error_detected_and_returned_not_raised():
    good = {"name": "a", "line1": SL100001[0], "line2": SL100001[1]}
    bad = {"name": "STARLINK-1048", "line1": SL1048[0], "line2": SL1048[1]}
    kept, failing = check_lines([bad, good], EPOCH_1048)
    assert kept == [good]
    assert failing == [(bad, "propagation error 1 at now + 24 h")]


def test_a_line_stale_at_publish_time_is_a_propagation_failure():
    # STARLINK-30235 at commit 013133d: epoch 40 h before the stamp, SGP4 error 1 from epoch + 32 h
    e = {"name": "STARLINK-30235", "line1": SL30235[0], "line2": SL30235[1]}
    kept, failing = check_lines([e], STAMP_30235)
    assert kept == []
    assert [(f[0], f[1].startswith("propagation error 1 at now")) for f in failing] == [(e, True)]


def test_the_same_lines_pass_when_now_is_the_epoch():
    e = {"name": "STARLINK-30235", "line1": SL30235[0], "line2": SL30235[1]}
    assert check_lines([e], EPOCH_30235) == ([e], [])
    assert check_lines([e], EPOCH_30235 + timedelta(hours=6)) == ([e], [])


def test_bad_checksum_rejected():
    l1 = SL100001[0]
    bad = l1[:68] + str((checksum(l1) + 1) % 10)
    with pytest.raises(ValidationError):
        check_lines([{"name": "a", "line1": bad, "line2": SL100001[1]}], NOW)


def test_short_line_rejected():
    with pytest.raises(ValidationError):
        check_lines([{"name": "a", "line1": USA354[0][:60], "line2": USA354[1]}], NOW)


def test_count_drop_limits():
    with pytest.raises(ValidationError):
        check_count(75, 100, 0.20, "x")
    check_count(81, 100, 0.20, "x")
    check_count(5, None, 0.20, "x")
