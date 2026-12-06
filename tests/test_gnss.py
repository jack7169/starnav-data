import json
import shutil
from pathlib import Path

from sgp4.api import Satrec

from pipeline import cli, gnss
from pipeline.config import CELESTRAK_GROUP_CSV, GNSS_GROUPS
from pipeline.fetch import Fetched, FetchError
from tests.conftest import COSMOS_2619

FIX = Path(__file__).parent / "fixtures" / "gnss"
NOW = "2026-12-06T00:00:00Z"
EXPECTED = [("GPS", 26407), ("GLONASS", 32275), ("GLONASS", 100460), ("GALILEO", 37846), ("BEIDOU", 41434)]


def _texts():
    return {g: (FIX / f"{g}.csv").read_text() for g, _ in GNSS_GROUPS}


def _run(tmp_path, csv_dir=FIX, out=None, fetcher=None):
    out = out or tmp_path / "gnss.json"
    stamp = tmp_path / "stamp.txt"
    argv = ["gnss", "--out", str(out), "--stamp", str(stamp), "--now", NOW]
    if csv_dir:
        argv += ["--csv-dir", str(csv_dir)]
    return cli.main(argv, fetcher=fetcher), out, stamp


class GroupFetcher:
    def __init__(self, missing=None):
        self.urls, self.missing = [], missing

    def get(self, url, *, max_bytes, etag=None, last_modified=None, headers=None):
        self.urls.append(url)
        for group, _ in GNSS_GROUPS:
            if url == CELESTRAK_GROUP_CSV.format(group=group) and group != self.missing:
                return Fetched(200, (FIX / f"{group}.csv").read_bytes(), None, None)
        raise FetchError(url)


def test_entries_carry_constellation_and_catalogue_number():
    entries = gnss.entries(_texts())
    assert [(e["constellation"], e["norad_id"]) for e in entries] == EXPECTED
    assert all(list(e) == ["name", "line1", "line2", "constellation", "norad_id"] for e in entries)


def test_six_digit_catalogue_number_written_in_alpha5():
    entry = gnss.entries(_texts())[2]
    assert (entry["name"], entry["line1"], entry["line2"]) == ("COSMOS 2619 (713K)", *COSMOS_2619)


def test_five_digit_matches_celestrak_text():
    ours = gnss.entries(_texts())[1]
    name, l1, l2 = (FIX / "cosmos2433.tle").read_text().splitlines()
    assert ours["name"] == name
    e1, r1, _ = Satrec.twoline2rv(ours["line1"], ours["line2"]).sgp4_tsince(720.0)
    e2, r2, _ = Satrec.twoline2rv(l1, l2).sgp4_tsince(720.0)
    assert e1 == 0 and e2 == 0
    assert max(abs(a - b) for a, b in zip(r1, r2)) < 0.01  # CSV .00051908 rounds to 0005191, CelesTrak text truncates


def test_cli_writes_list_and_stamp(tmp_path):
    code, out, stamp = _run(tmp_path)
    assert code == 0
    assert [(e["constellation"], e["norad_id"]) for e in json.loads(out.read_text())] == EXPECTED
    assert stamp.read_text() == NOW + "\n"


def test_cli_fetches_every_group_from_celestrak(tmp_path):
    fetcher = GroupFetcher()
    code, out, _ = _run(tmp_path, csv_dir=None, fetcher=fetcher)
    assert code == 0
    assert fetcher.urls == [CELESTRAK_GROUP_CSV.format(group=g) for g, _ in GNSS_GROUPS]
    assert len(json.loads(out.read_text())) == len(EXPECTED)


def test_one_failing_group_exits_3_and_writes_nothing(tmp_path):
    code, out, stamp = _run(tmp_path, csv_dir=None, fetcher=GroupFetcher(missing="galileo"))
    assert code == 3
    assert not out.exists() and not stamp.exists()


def test_missing_group_csv_exits_3(tmp_path):
    partial = tmp_path / "csv"
    partial.mkdir()
    for group in ("gps-ops", "glo-ops", "beidou"):
        shutil.copy(FIX / f"{group}.csv", partial)
    code, out, stamp = _run(tmp_path, csv_dir=partial)
    assert code == 3
    assert not out.exists() and not stamp.exists()


def test_constellation_drop_fails_validation_and_leaves_files(tmp_path, capsys):
    out = tmp_path / "gnss.json"
    out.write_text(json.dumps([{"constellation": "GLONASS"}] * 3 + [{"constellation": "GPS"}]) + "\n")
    before = out.read_text()
    code, _, stamp = _run(tmp_path, out=out)
    assert code == 1                      # GLONASS 3 -> 2: more than 20% lost, though GPS holds
    assert "GNSS GLONASS: count fell from 3 to 2" in capsys.readouterr().err
    assert out.read_text() == before and not stamp.exists()
