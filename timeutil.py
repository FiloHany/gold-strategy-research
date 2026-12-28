"""
Clock conversions.

MT5 bar and tick times are the *server's wall clock* written as if it were UTC
("server epoch"). MetaQuotes-Demo's clock, measured from the data (coverage.py):

  - from the weekend of 28-29 May 2011 on: Eastern European time, UTC+2 in winter and
    UTC+3 in summer, switching on the EU dates (last Sunday of March / October).
    Proof: v1's journal logs both the server bar time and the PC's UTC clock; the
    offset went 3 h -> 2 h on 2026-10-25 (EU change), not on 2026-11-01 (US change).
    NFP/CPI spikes in the weeks where US and EU DST differ land in the bar this rule
    predicts in every year 2012-2026, and the daily CME break moves to server 23:00
    in exactly those weeks.
  - before that: Central European time (UTC+1 / UTC+2, EU dates). NFP/CPI/FOMC spikes
    from Dec 2009 to mid-May 2011 all sit one hour earlier than the EET rule puts them;
    from 3 June 2011 on they fit EET. The switch lies between 13 May and 3 June 2011
    and is set to the closed weekend of 28-29 May. Before Nov 2009 only H4/D1 bars
    exist, which cannot resolve one hour; CET is assumed (same feed).

An earlier version assumed New York + 7 h. That is the same as EET except in the
~4 weeks a year when US and EU daylight time differ, where it was 1 h wrong.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

import numpy as np

UTC = timezone.utc
CET = ZoneInfo("Europe/Berlin")      # UTC+1 / UTC+2, EU rules
EET = ZoneInfo("Europe/Athens")      # UTC+2 / UTC+3, EU rules
ERA_SWITCH_UTC = int(datetime(2011, 5, 28, tzinfo=UTC).timestamp())


def _zone_at(t: datetime) -> ZoneInfo:
    return CET if t.timestamp() < ERA_SWITCH_UTC else EET


@lru_cache(maxsize=None)
def _transitions(first_year: int = 1999, last_year: int = 2031) -> tuple[np.ndarray, np.ndarray]:
    """UTC instants where the server offset changes, and the offset (s) from each instant on."""
    edges, offs = [], []
    t = datetime(first_year, 1, 1, tzinfo=UTC)
    end = datetime(last_year, 1, 1, tzinfo=UTC)
    prev = None
    while t < end:
        off = int(t.astimezone(_zone_at(t)).utcoffset().total_seconds())
        if off != prev:
            edges.append(int(t.timestamp()))
            offs.append(off)
            prev = off
        t += timedelta(hours=1)
    return np.array(edges, dtype=np.int64), np.array(offs, dtype=np.int64)


def server_offset_utc(utc_epoch):
    """Server-minus-UTC offset in seconds for UTC epoch seconds (scalar or array)."""
    edges, offs = _transitions()
    idx = np.searchsorted(edges, np.asarray(utc_epoch, dtype=np.int64), side="right") - 1
    return offs[idx]


def server_to_utc(server_epoch):
    """Server-epoch seconds -> real UTC epoch seconds (scalar or array).

    The offset is looked up at server-2h, then corrected once: exact except inside the
    hour the server clock repeats each October (Sunday ~03:00 server, gold is closed)."""
    s = np.asarray(server_epoch, dtype=np.int64)
    guess = s - 2 * 3600
    return s - server_offset_utc(s - server_offset_utc(guess))


def utc_to_server(utc_epoch):
    u = np.asarray(utc_epoch, dtype=np.int64)
    return u + server_offset_utc(u)


def iso(epoch: float) -> str:
    return datetime.fromtimestamp(float(epoch), UTC).strftime("%Y-%m-%d %H:%M")
