import shutil
import subprocess
from pathlib import Path

import pytest
from sgp4.api import Satrec

from conftest import COSMOS_2619, SL100001, USA354
from pipeline.contract import expected_positions
from pipeline.jsonio import read_json, write_json
from pipeline.tleformat import checksum, export_lines

CONTRACT = Path(__file__).parent / "contract"

pytestmark = pytest.mark.skipif(
    not (shutil.which("node") and (CONTRACT / "node_modules" / "satellite.js").exists()),
    reason="node or satellite.js not installed",
)


def _usa(mean_motion=None):
    sat = Satrec.twoline2rv(*USA354)
    l1, l2 = export_lines(sat, 80012, "24096A")
    if mean_motion:
        l2 = l2[:52] + mean_motion + l2[63:68]
        l2 += str(checksum(l2 + "0") % 10)
    return {"name": "USA 354", "line1": l1, "line2": l2}


def _write(tmp_path, name, entry):
    path = tmp_path / name
    write_json(path, [entry])
    return str(path)


def _node(*args):
    return subprocess.run(["node", str(CONTRACT / "check.mjs"), *args],
                          capture_output=True, text=True)


def _expected(tmp_path, files):
    entries = [e for f in files for e in read_json(f, [])]
    path = tmp_path / "expected.json"
    write_json(path, expected_positions(entries))
    return str(path)


def test_contract_passes_for_valid_files(tmp_path):
    starlink = _write(tmp_path, "a.json", {"name": "STARLINK-100001", "line1": SL100001[0], "line2": SL100001[1]})
    usa = _write(tmp_path, "b.json", _usa())
    expected = _expected(tmp_path, [starlink, usa])
    result = _node(expected, starlink, usa)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 entries checked" in result.stdout


def test_contract_passes_for_six_digit_gnss_entry(tmp_path):
    entry = {"name": "COSMOS 2619 (713K)", "line1": COSMOS_2619[0], "line2": COSMOS_2619[1],
             "constellation": "GLONASS", "norad_id": 100460}
    gnss = _write(tmp_path, "g.json", entry)
    result = _node(_expected(tmp_path, [gnss]), gnss)
    assert result.returncode == 0, result.stdout + result.stderr


def test_contract_fails_for_changed_orbit(tmp_path):
    starlink = _write(tmp_path, "a.json", {"name": "STARLINK-100001", "line1": SL100001[0], "line2": SL100001[1]})
    usa = _write(tmp_path, "b.json", _usa())
    expected = _expected(tmp_path, [starlink, usa])
    changed = _write(tmp_path, "c.json", _usa("14.98713484"))
    result = _node(expected, starlink, changed)
    assert result.returncode == 1
    assert "USA 354" in result.stdout + result.stderr


def test_contract_fails_for_expected_name_missing_from_files(tmp_path):
    starlink = _write(tmp_path, "a.json", {"name": "STARLINK-100001", "line1": SL100001[0], "line2": SL100001[1]})
    usa = _write(tmp_path, "b.json", _usa())
    expected = _expected(tmp_path, [starlink, usa])
    result = _node(expected, starlink)
    assert result.returncode == 1
    assert "USA 354" in result.stdout


def test_contract_fails_for_malformed_expected_position(tmp_path):
    starlink = _write(tmp_path, "a.json", {"name": "STARLINK-100001", "line1": SL100001[0], "line2": SL100001[1]})
    expected = _expected(tmp_path, [starlink])
    data = read_json(expected, {})
    data["positions"]["STARLINK-100001"][0] = [0.0, 0.0]
    write_json(expected, data)
    assert _node(expected, starlink).returncode == 1
