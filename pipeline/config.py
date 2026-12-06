"""All spec thresholds and constants. Imported everywhere, never retyped."""
import math
from datetime import datetime, timedelta, timezone

UTC = timezone.utc
USER_AGENT = "StarNav/1.2 (github.com/jack7169/starnav-data)"
MIN_REQUEST_INTERVAL_S = 1.0; MAX_MESSAGES_PER_RUN = 40
CELESTRAK_GROUP_CSV = "https://celestrak.org/NORAD/elements/gp.php?GROUP={group}&FORMAT=csv"
CELESTRAK_STARLINK_CSV = CELESTRAK_GROUP_CSV.format(group="starlink")
GNSS_GROUPS = (("gps-ops", "GPS"), ("glo-ops", "GLONASS"), ("galileo", "GALILEO"), ("beidou", "BEIDOU"))
CELESTRAK_SATCAT_CSV = "https://celestrak.org/pub/satcat.csv"
MCCANTS_ZIP = "https://www.mmccants.org/tles/classfd.zip"
SEESAT_BASE = "https://www.satobs.org/seesat"
MIRROR_REPO = "caelo-works/tle-mirror"
MAX_BYTES = {"csv": 20_000_000, "zip": 1_000_000, "page": 2_000_000, "api": 2_000_000}
MCCANTS_MAX_UNCOMPRESSED = 2_000_000
SATCAT_REFRESH = timedelta(hours=20); SEESAT_PREVIOUS_MONTH_DAYS = 3; SEESAT_MAX_MONTHS_BACK = 3
NOMINAL_MEAN_MOTION = 14.9671; MEAN_MOTION_TOL = 0.001
SHELL_INCLINATION_DEG = 70.0; INCLINATION_TOL_DEG = 0.1
SEC_PER_DEG = 86400.0 / 14.96713484 / 360.0          # 16.0351 s per degree of orbit
SHELL_PERIOD_MIN = (96.0, 96.4); SHELL_INCL_CAT_DEG = (69.8, 70.2)   # catalogue "inside the shell"
GRID_REF = datetime(2026, 12, 1, tzinfo=UTC); GRID_RAAN0_DEG = 13.049; GRID_U0_DEG = 5.299
PLANE_SPACING_DEG = 15.0; SLOT_SPACING_DEG = 12.0; PHASE_STEP_DEG = 1.5
N_PLANES = 24; N_SLOTS = 30; SAME_PLANE_TOL_DEG = 1.5
PASS_MAX_GAP = timedelta(minutes=10); PASS_MIN_POSITIONS = 2; PASS_MAX_POSITIONS = 7
REDUCE_WINDOW_S = 120.0; REDUCE_STEP_S = 0.25
OBS_AFTER_POST_TOLERANCE = timedelta(minutes=10)
GROUP_WINDOW = timedelta(hours=12); RETIME_MIN_LEAD = timedelta(hours=12)
GATE_SIDEWAYS_KM = 8.0; GATE_TIMING_MIN_S = 4.0; GATE_TIMING_SIGMAS = 5.0
MERGE_MAX_SEP_S = 6.0; MERGE_MAX_SET_AGE = timedelta(days=120)
TENTATIVE_AGE = timedelta(days=120); STALE_AGE = timedelta(days=90)
RETIRE_AGE = timedelta(days=240); LOW_PUBLISH_AGE = timedelta(days=10)
LOW_CLASS_ENABLED = True
SCORE_WINDOW = timedelta(days=120); MIN_BAND_N = 30
BANDS = (("0-3", 0, 3), ("3-7", 3, 7), ("7-14", 7, 14), ("14-30", 14, 30), ("30-60", 30, 60), ("60+", 60, math.inf))
FALLBACK_OPERATIONAL = {"0-3": (0.56, 1.71), "3-7": (0.79, 2.32), "7-14": (0.83, 2.02),
                        "14-30": (1.18, 3.04), "30-60": (1.60, 3.45), "60+": (1.68, 3.62)}   # (p68_s, p95_s)
FALLBACK_LOW = (15.0, 15.0)
STATION_ZERO = "9926"; STATION_WINDOW = timedelta(days=60); STATION_MIN_N = 30
UNID_BASE = 80000; UNID_MAX = 89999
ALT_RANGE_KM = (250.0, 700.0); EARTH_RADIUS_KM = 6378.137; EARTH_POLAR_RADIUS_KM = 6356.752   # WGS84
MAX_OPERATIONAL_DROP = 0.10; MAX_STARLINK_DROP = 0.20; MAX_GNSS_DROP = 0.20   # GNSS: per constellation
SOURCE_ALERT_AGE = timedelta(days=3)
REPLAY_CUT = datetime(2026, 9, 15, tzinfo=UTC); REPLAY_NOW = datetime(2026, 11, 29, tzinfo=UTC)
REPLAY_MARKS = {"0-3": (0.50, 2.0), "3-14": (0.70, 2.7), "14-60": (1.2, 3.8), "60+": (1.5, 4.2)}   # (median_s, p95_s)
REPLAY_BASELINE_P95_RATIO = 0.7; REPLAY_SIDEWAYS_KM = (2.0, 5.0); REPLAY_MIN_ASSOCIATION = 0.98
RELABEL_PAIRS = (("62163", "99005"), ("62164", "99037"), ("62536", "99069"), ("63333", "99064"),
                 ("63334", "99074"), ("63335", "99079"), ("63338", "99090"), ("63339", "99128"),
                 ("63340", "99132"), ("63341", "99141"), ("63342", "99144"))
