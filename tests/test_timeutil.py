"""Server clock checkpoints measured from the data (see timeutil.py)."""
from datetime import datetime, timezone

import numpy as np
import pytest

from timeutil import server_offset_utc, server_to_utc, utc_to_server

UTC = timezone.utc


def _off_h(y, m, d, h=12):
    return int(server_offset_utc(int(datetime(y, m, d, h, tzinfo=UTC).timestamp()))) / 3600


@pytest.mark.parametrize("date, hours", [
    # v1 journal: server bar time vs PC UTC clock
    ((2026, 10, 23), 3), ((2026, 10, 26), 2), ((2026, 10, 30), 2), ((2026, 11, 2), 2), ((2026, 12, 14), 2),
    # US already on daylight time, EU not yet: EET stays +2 (New York + 7 would say +3)
    ((2026, 3, 18), 2), ((2026, 3, 30), 3),
    # EET era, winter / summer
    ((2012, 1, 10), 2), ((2012, 7, 10), 3), ((2011, 6, 3), 3),
    # CET era before the end of May 2011
    ((2010, 1, 8), 1), ((2010, 7, 16), 2), ((2011, 5, 13), 2), ((2008, 1, 4), 1),
])
def test_offset_checkpoints(date, hours):
    assert _off_h(*date) == hours


def test_round_trip_on_trading_hours():
    rng = np.random.default_rng(0)
    u = rng.integers(int(datetime(2008, 1, 1, tzinfo=UTC).timestamp()), int(datetime(2027, 1, 1, tzinfo=UTC).timestamp()), 20000)
    s = utc_to_server(u)
    wd = ((s // 86400) + 3) % 7                      # server weekday, Mon = 0
    trading = wd < 5
    assert np.array_equal(server_to_utc(s[trading]), u[trading])
