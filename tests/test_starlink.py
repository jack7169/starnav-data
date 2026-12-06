import json
from pathlib import Path

import pytest
from sgp4.api import Satrec

from pipeline import cli
from pipeline.fetch import SourceFormatError
from pipeline.celestrak import entries_from_csv as _entries_from_csv
from tests.conftest import SL100001, SL1048, SL30235

FIX = Path(__file__).parent / "fixtures"
# A CelesTrak CSV row carrying STARLINK-1048's elements from commit 013133d (see SL1048).
ROW_1048 = ("STARLINK-1048,2019-074AS,2026-11-29T00:00:02.000160,16.43092233,.0007735,53.0215,"
            "293.3363,256.7705,118.5364,0,U,44753,999,601,.11902E-2,.28185248,.12419E-4\n")
# STARLINK-30235's elements from commit 013133d, as a CelesTrak CSV row (see SL30235).
ROW_30235 = ("STARLINK-30235,2023-096E,2026-11-27T12:28:39.544896,16.23784827,.0008073,42.9902,"
             "144.5677,299.4543,60.5538,0,U,57294,999,18820,.38753E-2,.10739967,.90354E-5\n")


def entries_from_csv(text):
    return _entries_from_csv(text, "Starlink")


def _sample():
    return (FIX / "starlink_sample.csv").read_text()


def test_row_1048_writes_the_real_lines():
    (entry,) = entries_from_csv(_sample().splitlines()[0] + "\n" + ROW_1048)
    assert (entry["name"], entry["line1"], entry["line2"]) == ("STARLINK-1048", *SL1048)


def test_unpropagatable_entry_dropped_and_the_rest_published(tmp_path, capsys):
    src = tmp_path / "with-1048.csv"
    src.write_text(_sample() + ROW_1048)
    code, out, stamp = _run(tmp_path, src)
    assert code == 0
    assert [e["name"] for e in json.loads(out.read_text())] == ["STARLINK-1008", "STARLINK-38128"]
    assert stamp.read_text() == "2026-12-05T18:00:00Z\n"
    err = capsys.readouterr().err
    assert "dropped 1 " in err and "STARLINK-1048 (propagation error 1 at now" in err


def test_row_30235_writes_the_real_lines():
    (entry,) = entries_from_csv(_sample().splitlines()[0] + "\n" + ROW_30235)
    assert (entry["line1"], entry["line2"]) == SL30235


def test_line_stale_at_publish_time_is_dropped_and_the_rest_published(tmp_path, capsys):
    src = tmp_path / "with-30235.csv"
    src.write_text(_sample() + ROW_30235)
    out, stamp = tmp_path / "out.json", tmp_path / "stamp.txt"
    code = cli.main(["starlink", "--out", str(out), "--stamp", str(stamp), "--csv", str(src),
                     "--now", "2026-11-29T04:21:39Z"])
    assert code == 0
    assert [e["name"] for e in json.loads(out.read_text())] == ["STARLINK-1008", "STARLINK-38128"]
    assert "STARLINK-30235 (propagation error 1 at now" in capsys.readouterr().err


def test_dropped_entries_count_toward_the_drop_limit(tmp_path, capsys):
    out = tmp_path / "out.json"
    out.write_text(json.dumps([{"name": "x", "line1": "a", "line2": "b"}] * 3) + "\n")
    before = out.read_text()
    src = tmp_path / "with-1048.csv"
    src.write_text(_sample() + ROW_1048)
    code, _, stamp = _run(tmp_path, src, out)
    assert code == 1                      # 2 of 3 left after the drop: more than 20% lost
    assert "count fell from 3 to 2" in capsys.readouterr().err
    assert out.read_text() == before and not stamp.exists()


def test_entries_sorted_and_six_digit_exact():
    entries = entries_from_csv(_sample())
    assert [e["name"] for e in entries] == ["STARLINK-1008", "STARLINK-38128"]
    assert (entries[1]["line1"], entries[1]["line2"]) == SL100001


def test_five_digit_matches_celestrak_text():
    entry = entries_from_csv(_sample())[0]
    ours = Satrec.twoline2rv(entry["line1"], entry["line2"])
    l1, l2 = (FIX / "starlink_sample.tle").read_text().splitlines()[1:3]
    theirs = Satrec.twoline2rv(l1, l2)
    e1, r1, _ = ours.sgp4_tsince(720.0)
    e2, r2, _ = theirs.sgp4_tsince(720.0)
    assert e1 == 0 and e2 == 0
    assert max(abs(a - b) for a, b in zip(r1, r2)) < 0.002  # CSV 0.00046007 rounds to 0004601, CelesTrak text truncates to 0004600


def test_html_error_page_is_skipped(tmp_path):
    html = "<html><body>Error</body></html>"
    with pytest.raises(SourceFormatError):
        entries_from_csv(html)
    src = tmp_path / "err.csv"
    src.write_text(html)
    out = tmp_path / "out.json"
    code = cli.main(["starlink", "--out", str(out), "--stamp", str(tmp_path / "s.txt"), "--csv", str(src)])
    assert code == 3
    assert not out.exists()


def test_header_only_csv_is_rejected():
    header = _sample().splitlines()[0] + "\n"
    with pytest.raises(SourceFormatError):
        entries_from_csv(header)


def test_cli_writes_shape_and_stamp(tmp_path):
    out, stamp = tmp_path / "out.json", tmp_path / "stamp.txt"
    code = cli.main(["starlink", "--out", str(out), "--stamp", str(stamp),
                     "--csv", str(FIX / "starlink_sample.csv"), "--now", "2026-12-05T18:00:00Z"])
    assert code == 0
    data = json.loads(out.read_text())
    assert isinstance(data, list) and len(data) == 2
    assert all(list(e) == ["name", "line1", "line2"] for e in data)
    assert stamp.read_text() == "2026-12-05T18:00:00Z\n"


def _run(tmp_path, csv_path, out=None):
    out = out or tmp_path / "out.json"
    stamp = tmp_path / "stamp.txt"
    return cli.main(["starlink", "--out", str(out), "--stamp", str(stamp), "--csv", str(csv_path),
                     "--now", "2026-12-05T18:00:00Z"]), out, stamp


def test_count_drop_fails_validation_and_leaves_files(tmp_path):
    out = tmp_path / "out.json"
    out.write_text(json.dumps([{"name": "x", "line1": "a", "line2": "b"}] * 100) + "\n")
    stamp = tmp_path / "stamp.txt"
    stamp.write_text("old\n")
    before = out.read_text()
    code, _, _ = _run(tmp_path, FIX / "starlink_sample.csv", out)
    assert code == 1
    assert out.read_text() == before and stamp.read_text() == "old\n"


def test_garbled_row_exits_3_and_writes_nothing(tmp_path):
    src = tmp_path / "bad.csv"
    src.write_text(_sample().splitlines()[0] + "\nSTARLINK-1,2026-001A,notadate,abc\n")
    code, out, stamp = _run(tmp_path, src)
    assert code == 3
    assert not out.exists() and not stamp.exists()


def test_missing_csv_exits_3(tmp_path):
    code, out, stamp = _run(tmp_path, tmp_path / "nope.csv")
    assert code == 3
    assert not out.exists() and not stamp.exists()
