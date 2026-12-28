"""
GoldCore bar-replay engine: one position at a time per strategy, decisions on CLOSED bars only,
every trade with a hard stop from the moment it is filled.

Fill rules (from the experiments/loser harness, extended):
  - a signal decided at the close of bar i is filled at the OPEN of bar i+1 (market order):
      long  pays the ask: open + CostModel.market_cost_pips (spread + drift, floors, level)
      short sells the bid: open - CostModel.sell_entry_drift_pips (13-14 UTC drift)
  - the stop is placed `risk` away from the fill (or at an absolute level, S5) and only moves in
    the trade's favour; trailing updates are made at a bar close and work from the next bar
  - a long's SL / TP trigger on the bid; a short's on the ask (bid + CostModel.spread_pips)
  - stop fills: level -/+ the real-broker expected slippage (inside a news window: the news tail);
    a bar that opens beyond the stop fills at its open if that is worse (gap)
  - take-profits are limits: filled at the level (a gap through it fills at the better open)
  - a bar touching both SL and TP is resolved on M1 bars; same M1 minute or no M1 data -> SL first
  - time exits close by market at the bar open; the end of the data at the last close
  - swap per server rollover on Mon-Fri nights, Wednesday x3 (MetaQuotes-Demo points x level)
Results are in R = the risk distance at the fill.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

import config
from costs import CostModel
from data import Bars, M1Path, in_windows, news_windows

PIP = config.PIP
CHUNK = 256


@dataclass
class Signals:
    name: str
    side: np.ndarray                         # int8 per bar: +1 long / -1 short / 0, decided at bar close
    sl_dist: np.ndarray | None = None        # risk distance (price) per signal bar
    sl_level: np.ndarray | None = None       # or an absolute stop level per signal bar
    tp_r: float | None = None                # take-profit at tp_r x risk from the fill
    trail_long: np.ndarray | None = None     # level a long's stop may trail up to (known at bar close)
    trail_short: np.ndarray | None = None
    chandelier_k: float | None = None        # ATR trail from the best price since entry
    atr: np.ndarray | None = None
    exit_at: np.ndarray | None = None        # per signal bar: index of the bar whose OPEN closes it by market
    params: dict = field(default_factory=dict)


def swap_nights(day0: int, day1: int) -> int:
    """Rollovers from server day day0 to day1 (epoch days): Mon-Fri nights, Wednesday x3."""
    n = 0
    for d in range(day0, day1):
        wd = (d + 3) % 7                      # 0 = Monday
        if wd < 5:
            n += 3 if wd == 2 else 1
    return n


def cost_arrays(b: Bars, cm: CostModel) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorised CostModel.market_cost_pips / sell_entry_drift_pips / spread_pips per bar, in price."""
    entry = np.asarray(cm.entry_pips_by_hour, float)[b.hour]
    drift = np.asarray(cm.sell_entry_drift_pips_by_hour, float)[b.hour]
    scale = np.ones(len(b)) if cm.fixed_pips else b.o / cm.ref_price
    floor = config.SPREAD_FLOOR_PIPS
    buy = np.maximum(np.maximum(entry * scale, floor), b.spread)
    spread = np.maximum(buy - drift * scale, floor)
    return buy * cm.mult * PIP, drift * scale * cm.mult * PIP, spread * cm.mult * PIP


class Engine:
    def __init__(self, bars: Bars, cm: CostModel, m1: M1Path | None) -> None:
        self.b = bars
        self.cm = cm
        self.m1 = m1
        self.news = news_windows()
        self.buy_cost, self.sell_drift, self.spr = cost_arrays(bars, cm)
        self.bar_news = in_windows(bars.tu, self.news) | in_windows(bars.tu + bars.sec - 1, self.news)
        self.swap_long = cm.swap_long_points * config.POINT * cm.mult
        self.swap_short = cm.swap_short_points * config.POINT * cm.mult

    # ------------------------------------------------------------------ helpers
    def _slip(self, level: float, news: bool) -> float:
        return self.cm.stop_slip_pips_expected(level, news) * PIP

    def _m1(self, j: int):
        if self.m1 is None:
            return None
        s = self.m1.between(int(self.b.t[j]), int(self.b.t[j]) + self.b.sec)
        return s if s.stop > s.start else None

    def _minute_utc(self, j: int, m1_index: int) -> int:
        return int(self.b.tu[j]) + (int(self.m1.t[m1_index]) - int(self.b.t[j]))

    def _first_touch(self, j: int, side: int, sl: float, tp: float, spread: float):
        """('sl' | 'tp' | None, UTC minute of the touch or None) from the M1 path inside bar j."""
        s = self._m1(j)
        if s is None:
            return None, None
        hh, ll = self.m1.h[s], self.m1.l[s]
        if side > 0:
            hs, ht = ll <= sl, hh >= tp
        else:
            hs, ht = hh + spread >= sl, ll + spread <= tp
        ks = int(np.argmax(hs)) if hs.any() else None
        kt = int(np.argmax(ht)) if ht.any() else None
        if ks is None and kt is None:
            return None, None
        if kt is None or (ks is not None and ks <= kt):
            return "sl", self._minute_utc(j, s.start + ks)
        return "tp", self._minute_utc(j, s.start + kt)

    # ------------------------------------------------------------------ one trade
    def _stops(self, sig: Signals, side: int, js: np.ndarray, e: int, sl_run: float, best: float):
        """Stop level in force during each bar of js, and the running best price for the chandelier."""
        if sig.trail_long is None and sig.chandelier_k is None:
            return np.full(len(js), sl_run), best
        prev = js - 1
        valid = prev >= e
        if sig.chandelier_k is not None:
            hl = np.where(valid, self.b.h[prev] if side > 0 else self.b.l[prev], -np.inf if side > 0 else np.inf)
            run = (np.maximum if side > 0 else np.minimum).accumulate(np.r_[best, hl])[1:]
            lvl = run - side * sig.chandelier_k * sig.atr[prev]
            best = float(run[-1])
        else:
            lvl = (sig.trail_long if side > 0 else sig.trail_short)[prev].astype(float)
        lvl = np.where(valid, lvl, np.nan)
        if side > 0:
            slv = np.maximum.accumulate(np.fmax(lvl, sl_run))
        else:
            slv = np.minimum.accumulate(np.fmin(lvl, sl_run))
        return slv, best

    def _trade(self, sig: Signals, i: int, last: int) -> dict | None:
        b = self.b
        side = int(sig.side[i])
        e = i + 1
        if side > 0:
            entry_cost = float(self.buy_cost[e])
            entry = b.o[e] + entry_cost
        else:
            entry_cost = float(self.sell_drift[e])
            entry = b.o[e] - entry_cost
        if sig.sl_level is not None:
            sl0 = float(sig.sl_level[i])
            risk = (entry - sl0) * side
        else:
            risk = float(sig.sl_dist[i])
            sl0 = entry - side * risk
        if not np.isfinite(risk) or risk <= 0:
            return None
        tp = entry + side * sig.tp_r * risk if sig.tp_r else side * np.inf
        xt = int(sig.exit_at[i]) if sig.exit_at is not None and sig.exit_at[i] >= 0 else None
        if xt is not None:
            xt = max(xt, e)

        j0, sl_run, best = e, sl0, (-np.inf if side > 0 else np.inf)
        while True:
            j1 = min(j0 + CHUNK, last + 1)
            js = np.arange(j0, j1)
            slv, best = self._stops(sig, side, js, e, sl_run, best)
            if side > 0:
                o_, h_, l_ = b.o[js], b.h[js], b.l[js]
                gap_sl, hit_sl, gap_tp, hit_tp = o_ <= slv, l_ <= slv, o_ >= tp, h_ >= tp
            else:
                sp = self.spr[js]
                o_, h_, l_ = b.o[js] + sp, b.h[js] + sp, b.l[js] + sp
                gap_sl, hit_sl, gap_tp, hit_tp = o_ >= slv, h_ >= slv, o_ <= tp, l_ <= tp
            if js[0] == e:                   # the entry bar opens at the fill, not beyond a level
                gap_sl[0] = gap_tp[0] = False
            ev = hit_sl | hit_tp | gap_sl | gap_tp
            k = int(np.argmax(ev)) if ev.any() else None
            if xt is not None and xt < j1 and (k is None or xt <= js[k]):
                return self._market_exit(i, side, e, xt, entry, entry_cost, risk, "time", at_open=True)
            if k is not None:
                j, sl_j = int(js[k]), float(slv[k])
                spread = float(self.spr[j]) if side < 0 else 0.0
                trail = sl_j != sl0
                if gap_sl[k]:
                    news = bool(self.bar_news[j])
                    slip = self._slip(sl_j, news)
                    fill = min(float(o_[k]), sl_j - slip) if side > 0 else max(float(o_[k]), sl_j + slip)
                    return self._done(i, side, e, j, entry, entry_cost, risk, fill, "sl_gap", slip, news, False, True, spread)
                if gap_tp[k]:
                    return self._done(i, side, e, j, entry, entry_cost, risk, float(o_[k]), "tp_gap", 0.0, False, False, True, spread)
                amb = bool(hit_sl[k] and hit_tp[k])
                which, minute = (self._first_touch(j, side, sl_j, tp, spread) if (amb or hit_sl[k]) else ("tp", None))
                if which is None:
                    which = "sl" if hit_sl[k] else "tp"
                if amb and which == "tp" and minute is None:
                    which = "sl"
                if which == "sl":
                    news = bool(in_windows(np.array([minute]), self.news)[0]) if minute is not None else bool(self.bar_news[j])
                    slip = self._slip(sl_j, news)
                    return self._done(i, side, e, j, entry, entry_cost, risk, sl_j - side * slip,
                                      "trail" if trail else "sl", slip, news, amb, False, spread)
                return self._done(i, side, e, j, entry, entry_cost, risk, float(tp), "tp", 0.0, False, amb, False, spread)
            if j1 > last:
                return self._market_exit(i, side, e, last, entry, entry_cost, risk, "end", at_open=False)
            sl_run, j0 = float(slv[-1]), j1

    def _market_exit(self, i, side, e, x, entry, entry_cost, risk, kind, at_open: bool) -> dict:
        b = self.b
        px = float(b.o[x]) if at_open else float(b.c[x])
        if side > 0:
            return self._done(i, side, e, x, entry, entry_cost, risk, px, kind, 0.0, False, False, False, 0.0)
        cost = float(self.buy_cost[x])                      # buy back at the ask (+ drift)
        return self._done(i, side, e, x, entry, entry_cost, risk, px + cost, kind, 0.0, False, False, False, cost)

    def _done(self, i, side, e, x, entry, entry_cost, risk, fill, kind, slip, news, amb, gap, exit_cost) -> dict:
        b = self.b
        nights = swap_nights(int(b.t[e]) // 86400, int(b.t[x]) // 86400)
        swap = (self.swap_long if side > 0 else self.swap_short) * nights
        r_net = ((fill - entry) * side + swap) / risk
        r_gross = r_net + (entry_cost + exit_cost + slip - swap) / risk
        return {"side": side, "sig_i": i, "entry_i": e, "exit_i": x, "entry_tu": int(b.tu[e]), "exit_tu": int(b.tu[x]),
                "entry": entry, "exit": fill, "risk": risk, "sl_pips": risk / PIP, "kind": kind,
                "entry_spread_pips": float(self.spr[e]) / PIP, "entry_news": bool(self.bar_news[e]),
                "r_net": r_net, "r_gross": r_gross, "r_entry_cost": entry_cost / risk, "r_exit_cost": exit_cost / risk,
                "r_slip": slip / risk, "r_swap": -swap / risk, "news_exit": news, "ambiguous": amb, "gap": gap,
                "nights": nights}

    # ------------------------------------------------------------------ all trades of one signal set
    def run(self, sig: Signals, start: int | None = None, gate=None) -> list[dict]:
        """All trades of one signal set, one position at a time.

        gate (optional, the risk engine): called with each trade the strategy would take. It may
        decide only from the fields known at the fill (entry_tu, entry, sl_pips, entry_spread_pips,
        entry_news) and books the result itself if it admits the trade. A refused trade is never
        opened: the strategy stays flat and the next signal bar is considered."""
        b = self.b
        start = b.first_trade_index if start is None else start
        last = len(b) - 1
        idx = np.flatnonzero(sig.side[:last] != 0)
        idx = idx[idx >= start]
        trades, p = [], 0
        while p < len(idx):
            t = self._trade(sig, int(idx[p]), last)
            if t is None or (gate is not None and not gate(t)):
                p += 1
                continue
            trades.append(t)
            p = int(np.searchsorted(idx, t["exit_i"], side="left"))   # next decision: close of the exit bar
        return trades
