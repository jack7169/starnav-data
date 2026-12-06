import math
from datetime import datetime

import numpy as np
from sgp4.api import WGS72, Satrec, jday

from pipeline.model import ElementSet
from pipeline.tleformat import export_lines, parse_catnum, shifted_satrec

USA354 = ("1 59814U 24096A   26317.75188933 0.00000000  00000-0  00000-0 0    04",
          "2 59814  70.0159 296.5357 0002000 183.9225 176.0775 14.96713484    00")
SL100001 = ("1 A0001U 26160A   26339.42525361  .00026901  00000-0  91280-3 0  9998",
            "2 A0001  70.0006 353.1368 0003444 275.1834  84.8949 15.30426717 23621")
# COSMOS 2619 (catalogue number 100460) from its glo-ops row of 2026-12-05. CelesTrak's TLE feed
# leaves out catalogue numbers above 99,999, so these lines exist only as we write them.
COSMOS_2619 = ("1 A0460U 26194A   26337.09552208 -.00000056  00000-0  00000+0 0  9995",
               "2 A0460  64.7053 308.8948 0007850 271.2054  88.7001  2.13100994   933")
# STARLINK-1048 as published at commit 013133d of tle/starlink.json: re-entering (about 159 km),
# its lines parse but SGP4 returns error 1 within 24 hours of the epoch.
SL1048 = ("1 44753U 19074AS  26333.00002315  .28185248  12419-4  11902-2 0  9996",
          "2 44753  53.0215 293.3363 0007735 256.7705 118.5364 16.43092233  6012")

# STARLINK-30235 as published at commit 013133d (stamp 2026-11-29T04:21:39Z): its epoch is 40 h
# before that stamp and SGP4 returns error 1 from epoch + 32 h.
SL30235 = ("1 57294U 23096E   26331.51990214  .10739967  90354-5  38753-2 0  9999",
           "2 57294  42.9902 144.5677 0008073 299.4543  60.5538 16.23784827188207")


def pos(sat, when: datetime):
    """TEME km at a datetime."""
    jd, fr = jday(when.year, when.month, when.day, when.hour, when.minute,
                  when.second + when.microsecond / 1e6)
    e, r, _ = sat.sgp4(jd, fr)
    assert e == 0
    return np.array(r)


def make_set(label, *, epoch, first_seen, name="StarSh", dmean_anomaly_deg=0.0,
             mean_motion=14.96713484, inclination=None):
    """ElementSet built from USA354's elements, re-dated to `epoch` under `label`."""
    base = Satrec.twoline2rv(*USA354)
    sat = Satrec()
    sat.sgp4init(WGS72, "i", base.satnum, base.jdsatepoch + base.jdsatepochF - 2433281.5,
                 base.bstar, base.ndot, base.nddot, base.ecco, base.argpo,
                 base.inclo if inclination is None else math.radians(inclination),
                 (base.mo + math.radians(dmean_anomaly_deg)) % (2 * math.pi),
                 mean_motion * 2 * math.pi / 1440.0, base.nodeo)
    sat = shifted_satrec(sat, 0.0, redate_to=epoch)
    catnum = int(label) if label.isdigit() and int(label) >= 80000 else parse_catnum(label)
    line1, line2 = export_lines(sat, catnum, "24096A")
    return ElementSet(label, name, line1, line2, first_seen)
