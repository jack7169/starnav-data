from datetime import datetime

import pytest

from pipeline.config import UTC
from pipeline.iod import find_iod_lines, parse_iod_line

L1 = "61651 24 192H   9926 G 20261102174109155 17 25 0741097+851746 37 S"
L2 = "37162 10 046A   3983 G 20261106022654695 17 15 1609500+674743"
L3 = "A0178 26 174A   4353 G 20260808235839186 56 75 2155326+060092"
POSTED = datetime(2026, 11, 7, tzinfo=UTC)


def test_format_2():
    s = parse_iod_line(L1, POSTED)
    assert (s.label, s.station) == ("61651", "9926")
    assert s.obs_time == datetime(2026, 11, 2, 17, 41, 9, 155000, tzinfo=UTC)
    assert s.ra_deg == pytest.approx(115.27425, abs=1e-6)
    assert s.dec_deg == pytest.approx(85.291, abs=1e-6)


def test_format_1():
    s = parse_iod_line(L2, POSTED)
    assert s.ra_deg == pytest.approx(242.458333, abs=1e-6)
    assert s.dec_deg == pytest.approx(67.795278, abs=1e-6)


def test_format_7_and_alpha_label():
    s = parse_iod_line(L3, POSTED)
    assert s.label == "A0178"
    assert s.ra_deg == pytest.approx(328.885833, abs=1e-6)
    assert s.dec_deg == pytest.approx(6.0092, abs=1e-6)


def test_wrong_epoch_or_format_rejected():
    assert parse_iod_line(L1.replace(" 25 ", " 24 "), POSTED) is None
    assert parse_iod_line(L1.replace(" 25 ", " 45 "), POSTED) is None


def test_line_observed_after_post_is_dropped():
    assert parse_iod_line(L1, datetime(2026, 11, 2, 17, 0, tzinfo=UTC)) is None


def test_invalid_date_rejected():
    assert parse_iod_line(L1.replace("20261102", "20261302"), POSTED) is None


def test_find_iod_lines_skips_quotes_keeps_duplicates():
    text = f"hello\n> {L1}\n{L1}  \nnoise <b>x</b>\n{L2}\n{L1}\n"
    assert find_iod_lines(text) == [L1, L2, L1]
