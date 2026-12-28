"""
GoldCore cost model, from REAL fills (data/fills.csv, built by fills.py).

Components (all at three levels: base x1, stressed x1.5, severe x2):
  1. Entry / market-exit cost by UTC hour: what a market BUY paid over the signal bid
     (spread + drift), from the bots' own fills on MetaQuotes-Demo. Per-hour medians are
     shrunk toward the overall median (thin hours), but never below the median of an hour
     with >= 5 fills (keeps the ~7-pip 13-14 UTC US-data cost) nor below 1.9 pips (at the reference
     price). A long pays it at entry, a short pays it when it buys back (market exit).
     Tick split (ticksplit.py, results/entry_split.json): a buy's cost is the spread at the
     fill moment plus drift between the signal and the fill; the broker fills exactly at the
     quote. Outside 13-14 UTC drift is ~0 for both sides, so the cost is spread. At 13-14 UTC
     (US data at 08:30 ET in winter) the extra is drift from release spikes, not spread (the
     quoted spread is at its lowest then). Sells fill at the bid, so their spread is paid on
     the buy-back; at 13-14 UTC a market SELL entry also pays the drift part of that hour
     (hour cost minus the typical spread), so both sides carry the 13-14 surcharge.
     Weekday changes the quoted spread by <0.1 pip (results/spread_hour_weekday.csv): hour only.
  2. Stop slippage: MetaQuotes-Demo never slips stops (551 SL fills, all 0.0), so the
     real-broker distribution is added to EVERY stop in every backtest, base level included:
     verified real stop fills (JustMarkets, Equiti Live, OneRoyal), one value per event,
     in fraction of price. Outside news windows a stop draws from all events (tails
     included); inside a +-30 min NFP/CPI/FOMC window it draws from the top quartile.
     Take-profits are limit orders: real fills show no slippage.
  3. Swap per night (triple on the broker's rollover day) and commission per lot, from the
     MetaQuotes-Demo symbol spec (flagged: JustMarkets values replace them when its demo is up).
  Price scaling: costs are measured at the reference price (median fill price) and scaled by
  price / reference for history (user's choice); with_level(..., fixed_pips=True) is the fixed-pip
  check. The 1.9-pip floor applies AFTER scaling, and the engine passes each bar's recorded
  spread so a market entry never costs less than the broker showed then.

    python -B costs.py         -> results/stop_fills_verified.csv, results/cost_tables.md, results/cost_model.json
"""
from __future__ import annotations

import csv
import json
import pickle
import statistics as st
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np

import config
from timeutil import server_to_utc, utc_to_server

UTC = timezone.utc
PIP = config.PIP
LEVELS = config.COST_LEVELS
SHRINK_K = 10                    # pseudo-count pulling a thin hour toward the overall median
MIN_HOUR_FILLS = 5               # an hour with this many fills never costs less than their median
DRIFT_HOURS = (13, 14)           # UTC hours whose extra cost is drift (tick split), charged to sell entries too
LOSER_M1 = config.SOURCE / "experiments" / "loser" / "data" / "xauusd_m1.pkl"
NEWS = config.DATA / "news_events.csv"
VERIFY_WINDOW_MIN = 3            # the level must have traded within this many minutes before the fill
BASIS_TOL = 1.0                  # $: another broker's feed vs MetaQuotes-Demo (gold ~$3-4.5k)


# ------------------------------------------------------------------ inputs
def read_fills() -> list[dict]:
    return list(csv.DictReader(open(config.DATA / "fills.csv", encoding="utf-8")))


def parse_utc(s: str) -> float:
    return datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC).timestamp() + float("0." + s[20:23] if len(s) > 20 else 0)


def news_windows() -> np.ndarray:
    if not NEWS.exists():
        return np.zeros((0, 2))
    out = []
    for r in csv.DictReader(open(NEWS, encoding="utf-8")):
        a = datetime.strptime(r["window_start_utc"], "%Y-%m-%d %H:%M").replace(tzinfo=UTC).timestamp()
        b = datetime.strptime(r["window_end_utc"], "%Y-%m-%d %H:%M").replace(tzinfo=UTC).timestamp()
        out.append((a, b, r["event"]))
    return out


def in_news(t_utc: float, wins) -> str:
    for a, b, ev in wins:
        if a <= t_utc <= b:
            return ev
    return ""


class M1Bars:
    """Every MetaQuotes-Demo bar of one timeframe available locally (server-epoch times), newest source wins."""

    def __init__(self, tf: str = "M1") -> None:
        self.tf = tf
        parts = []
        if tf == "M1" and LOSER_M1.exists():
            with open(LOSER_M1, "rb") as f:
                b = pickle.load(f)
            parts.append(np.rec.fromarrays([np.array([x[k] for x in b]) for k in ("time", "open", "high", "low", "close", "spread")],
                                           names="time,open,high,low,close,spread"))
        for name in (f"sample_{tf}_stops.npz", f"bars_{tf}.npz"):
            p = config.DATA / name
            if p.exists():
                z = np.load(p)
                parts.append(np.rec.fromarrays([z[k] for k in ("time", "open", "high", "low", "close", "spread")],
                                               names="time,open,high,low,close,spread"))
        if not parts:
            self.t = np.zeros(0, dtype=np.int64)
            return
        allb = np.concatenate(parts)
        _, keep = np.unique(allb["time"][::-1], return_index=True)     # newest source wins
        allb = allb[::-1][keep]
        self.b = allb
        self.t = allb["time"].astype(np.int64)

    def window(self, s0: int, s1: int):
        """Bars opening in [s0, s1], plus the last bar before s0 (so a gap across a weekend or the
        daily break is seen as a move from that bar's close)."""
        if not len(self.t):
            return None
        i, j = np.searchsorted(self.t, s0), np.searchsorted(self.t, s1, side="right")
        if i == j:
            return None
        return self.b[max(i - 1, 0):j]


# ------------------------------------------------------------------ 1. stop fills
def verify_stops(fills: list[dict], bars: M1Bars, wins, coarse: M1Bars | None = None) -> list[dict]:
    """Real-broker SL fills checked against MetaQuotes-Demo bars: the stop level must lie inside
    the range traded in the few minutes before the fill (a stop is triggered by price crossing
    it, so a level far from where price was is a wrong match), and the fill price must be a price
    that traded then. Long stops are hit by the bid, short stops by the ask (bid + spread).
    Uses M1 (last bar before the window included, for gaps); falls back to M15 where M1 does
    not reach. Feed basis tolerance BASIS_TOL."""
    out = []
    for r in fills:
        if r["kind"] == "demo" or not r["exit_how"].startswith("SL"):
            continue
        t = parse_utc(r["exit_utc"])
        s = int(utc_to_server(int(t)))
        long = r["side"] == "buy"
        lvl, px = float(r["exit_level"]), float(r["exit_price"])
        row = {"server": r["server"], "symbol": r["symbol"], "pos": r["pos"], "side": r["side"],
               "exit_utc": r["exit_utc"][:19], "level": lvl, "fill": px, "slip_pips": float(r["exit_slip_pips"]),
               "news": in_news(t, wins), "bars": "", "status": "", "detail": ""}
        w, used = bars.window(s // 60 * 60 - VERIFY_WINDOW_MIN * 60, s // 60 * 60), "M1"
        if (w is None or len(w) == 0) and coarse is not None:
            w, used = coarse.window(s // 900 * 900, s // 900 * 900), "M15"
        if w is None or len(w) == 0:
            row["status"] = "no bars here"
            out.append(row)
            continue
        spr = w["spread"] * config.POINT
        if long:                                      # bid side
            lo, hi = float(w["low"].min()), float(w["high"].max())
        else:                                         # ask side
            lo, hi = float((w["low"] + spr).min()), float((w["high"] + spr).max())
        level_inside = lo - BASIS_TOL <= lvl <= hi + BASIS_TOL
        fill_inside = lo - BASIS_TOL <= px <= hi + BASIS_TOL
        row["bars"] = used
        row["detail"] = f"{'bid' if long else 'ask'} traded {lo:.2f}-{hi:.2f} over {len(w)} {used} bars ({(hi - lo) / PIP:.0f} pips)"
        row["status"] = ("verified" if level_inside and fill_inside else
                         "REJECTED: level not traded then" if not level_inside else "REJECTED: fill price not traded then")
        out.append(row)
    return out


def slip_events(verified: list[dict]) -> list[dict]:
    """One value per event: positions stopped at the same time and level on one account count once."""
    seen, ev = set(), []
    for r in verified:
        if r["status"] != "verified":
            continue
        key = (r["server"], r["exit_utc"][:16], r["level"])
        if key in seen:
            continue
        seen.add(key)
        ev.append({**r, "slip_frac": r["slip_pips"] * PIP / r["level"]})
    return ev


# ------------------------------------------------------------------ 2. entry cost by hour
def entry_cost_by_hour(fills: list[dict]) -> dict:
    buys = [r for r in fills if r["side"] == "buy" and r["entry_vs_signal_pips"] not in ("",)]
    sells = [r for r in fills if r["side"] == "sell" and r["entry_vs_signal_pips"] not in ("",)]
    allv = [float(r["entry_vs_signal_pips"]) for r in buys]
    overall = st.median(allv)
    by = defaultdict(list)
    for r in buys:
        by[int(r["fill_utc"][11:13])].append(float(r["entry_vs_signal_pips"]))
    table = {}
    for h in range(24):
        xs = by.get(h, [])
        med = st.median(xs) if xs else overall
        shrunk = (len(xs) * med + SHRINK_K * overall) / (len(xs) + SHRINK_K)
        table[h] = {"n": len(xs), "median": round(med, 2) if xs else None, "shrunk": round(shrunk, 2),
                    # conservative: never below the 1.9 floor, nor below what >= MIN_HOUR_FILLS real fills showed
                    "base": round(max(shrunk, config.SPREAD_FLOOR_PIPS,
                                      med if len(xs) >= MIN_HOUR_FILLS else 0.0), 2)}
    typical = st.median(v for h in range(24) if h not in DRIFT_HOURS for v in by.get(h, []))
    for h in range(24):
        table[h]["sell_entry_drift"] = round(max(0.0, table[h]["base"] - typical), 2) if h in DRIFT_HOURS else 0.0
    prices = [float(r["entry"]) for r in buys + sells]
    return {"typical_spread_part": round(typical, 2), "overall_buy_median": round(overall, 2), "overall_buy_mean": round(st.mean(allv), 2), "n_buys": len(allv),
            "sell_median": round(st.median(float(r["entry_vs_signal_pips"]) for r in sells), 2), "n_sells": len(sells),
            "ref_price": round(st.median(prices), 2), "by_hour": table}


# ------------------------------------------------------------------ 3. model used by the engine
@dataclass
class CostModel:
    ref_price: float
    entry_pips_by_hour: list[float]              # base, at ref_price
    stop_slip_frac_all: list[float]              # verified events, fraction of price
    stop_slip_frac_news: list[float]             # top quartile of the same events
    swap_long_points: float
    swap_short_points: float
    triple_swap_weekday: int                     # python weekday (Mon=0) whose night is charged 3x
    sell_entry_drift_pips_by_hour: list[float] = field(default_factory=lambda: [0.0] * 24)
    commission_per_lot: float = 0.0
    level: str = "base"
    fixed_pips: bool = False                     # True: no price scaling (second check)
    notes: list[str] = field(default_factory=list)

    @property
    def mult(self) -> float:
        return LEVELS[self.level]

    def _scale(self, price: float) -> float:
        return 1.0 if self.fixed_pips else price / self.ref_price

    def market_cost_pips(self, hour_utc: int, price: float, bar_spread_pips: float = 0.0) -> float:
        """Spread + drift paid by a market BUY (long entry, or short exit by market).
        Base = the hour's fill-measured cost scaled to the price, never below the 1.9-pip floor nor
        below the spread the broker's own bar recorded (older years: 2.4-5.5 pips at lower prices);
        then x1 / x1.5 / x2 for the level."""
        base = max(self.entry_pips_by_hour[hour_utc] * self._scale(price), config.SPREAD_FLOOR_PIPS, bar_spread_pips)
        return base * self.mult

    def spread_pips(self, hour_utc: int, price: float, bar_spread_pips: float = 0.0) -> float:
        """Quoted spread (ask - bid) used for a short's SL/TP triggers and for stop-order triggers:
        the market buy cost without the hour's drift part, same floors and level multiplier."""
        base = max(self.entry_pips_by_hour[hour_utc] * self._scale(price), config.SPREAD_FLOOR_PIPS, bar_spread_pips)
        base -= self.sell_entry_drift_pips_by_hour[hour_utc] * self._scale(price)
        return max(base, config.SPREAD_FLOOR_PIPS) * self.mult

    def sell_entry_drift_pips(self, hour_utc: int, price: float) -> float:
        """Drift paid by a market SELL entry (its spread is paid on the buy-back)."""
        return self.sell_entry_drift_pips_by_hour[hour_utc] * self._scale(price) * self.mult

    def stop_slip_pips_expected(self, price: float, news: bool) -> float:
        xs = self.stop_slip_frac_news if news else self.stop_slip_frac_all
        frac = float(np.mean(xs)) if xs else 0.0
        return (frac * (self.ref_price if self.fixed_pips else price) / PIP) * self.mult

    def stop_slip_pips_draw(self, rng: np.random.Generator, price: float, news: bool) -> float:
        xs = self.stop_slip_frac_news if news else self.stop_slip_frac_all
        frac = float(rng.choice(xs)) if xs else 0.0
        return (frac * (self.ref_price if self.fixed_pips else price) / PIP) * self.mult

    def swap_usd(self, side: int, nights: int, lots: float) -> float:
        pts = self.swap_long_points if side > 0 else self.swap_short_points
        return pts * config.POINT * config.CONTRACT * lots * nights * self.mult

    def with_level(self, level: str, fixed_pips: bool | None = None) -> "CostModel":
        d = dict(self.__dict__)
        d["level"] = level
        if fixed_pips is not None:
            d["fixed_pips"] = fixed_pips
        return CostModel(**d)


def backtest_bar_spread_pips(t_server: np.ndarray, spread_points: np.ndarray) -> np.ndarray:
    """Per-bar spread floor for backtests: the broker's recorded bar spread in pips; bars before
    2011 (no spread recorded on MetaQuotes-Demo) get config.PRE2011_BAR_SPREAD_PIPS (user, 2026-12-23)."""
    sp = np.asarray(spread_points, dtype=float) * config.POINT / PIP
    cut = int(datetime(2011, 1, 1, tzinfo=UTC).timestamp())
    pre = np.asarray(server_to_utc(np.asarray(t_server, dtype=np.int64))) < cut
    sp[pre] = np.maximum(sp[pre], config.PRE2011_BAR_SPREAD_PIPS)
    return sp


def load_swap_spec() -> tuple[float, float, int, str]:
    for p in sorted(config.DATA.glob("specs_MetaQuotes-Demo_XAUUSD.json")):
        s = json.loads(p.read_text())
        # MT5 swap_rollover3days: 0=Sunday..6=Saturday -> python weekday (Mon=0)
        return s["swap_long"], s["swap_short"], (s["swap_rollover3days"] - 1) % 7, f"symbol spec {p.name}"
    return -12.6, -4.6, 2, "MetaQuotes-Demo values used by the loser harness (Dec 2026); not yet re-read from MT5_Master"


def build(fills: list[dict], verified: list[dict]) -> CostModel:
    ec = entry_cost_by_hour(fills)
    ev = slip_events(verified)
    fr = sorted(e["slip_frac"] for e in ev)
    q75 = np.percentile(fr, 75) if fr else 0.0
    sl, ss, triple, src = load_swap_spec()
    return CostModel(ref_price=ec["ref_price"], entry_pips_by_hour=[ec["by_hour"][h]["base"] for h in range(24)],
                     sell_entry_drift_pips_by_hour=[ec["by_hour"][h]["sell_entry_drift"] for h in range(24)],
                     stop_slip_frac_all=fr, stop_slip_frac_news=[x for x in fr if x >= q75],
                     swap_long_points=sl, swap_short_points=ss, triple_swap_weekday=triple,
                     notes=[f"swap: {src}", "commission 0 on MetaQuotes-Demo (deal history of v1's demo account)"])


# ------------------------------------------------------------------ cost in R at typical stop sizes
def r_cost_table(cm: CostModel, bars: M1Bars, months: int = 12) -> list[dict]:
    """Typical H1/H4 stop sizes (k x ATR(14), median over the last `months` of M1 data rebuilt
    into H1/H4) and what costs mean in R: stop slippage per losing trade, and the market
    entry cost (average over the 24 hours) per trade."""
    import indicators as ind
    if not len(bars.t):
        return []
    t_end = int(bars.t[-1])
    sel = bars.t >= t_end - months * 30 * 86400
    b = bars.b[sel]
    out = []
    for tf, sec in (("H1", 3600), ("H4", 14400)):
        key = b["time"].astype(np.int64) // sec * sec
        uk, idx = np.unique(key, return_index=True)
        last = np.r_[idx[1:] - 1, len(key) - 1]
        h = np.maximum.reduceat(b["high"], idx)
        l = np.minimum.reduceat(b["low"], idx)
        c = b["close"][last]
        a = ind.atr(h, l, c, 14)
        atr_pips = float(np.nanmedian(a)) / PIP
        price = float(np.median(c))
        for k in (1.0, 2.0, 3.0):
            stop = k * atr_pips
            row = {"tf": tf, "atr14_pips": round(atr_pips, 1), "k_atr": k, "stop_pips": round(stop, 1)}
            for lvl in LEVELS:
                m = cm.with_level(lvl)
                slip = m.stop_slip_pips_expected(price, news=False)
                entry = float(np.mean([m.market_cost_pips(hh, price) for hh in range(24)]))
                row[f"slip_R_{lvl}"] = round(slip / stop, 4)
                row[f"entry_R_{lvl}"] = round(entry / stop, 4)
            out.append(row)
    return out


# ------------------------------------------------------------------ report
def main() -> None:
    fills = read_fills()
    wins = news_windows()
    bars = M1Bars("M1")
    ver = verify_stops(fills, bars, wins, coarse=M1Bars("M15"))
    with open(config.RESULTS / "stop_fills_verified.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(ver[0]))
        w.writeheader()
        w.writerows(ver)
    cm = build(fills, ver)
    ec = entry_cost_by_hour(fills)
    ev = slip_events(ver)
    lines = ["# GoldCore cost tables (Phase 1)", "",
             f"Reference price {cm.ref_price} (median fill price). Pips = $0.10. Base x1, stressed x1.5, severe x2.", "",
             "## Entry / market-exit cost by UTC hour (market BUY fill minus signal bid, pips at the reference price)",
             f"Buys n={ec['n_buys']}: median {ec['overall_buy_median']}, mean {ec['overall_buy_mean']}. "
             f"Sells n={ec['n_sells']}: median {ec['sell_median']} (filled at the bid: no extra cost).", "",
             "| UTC hour | fills | median | shrunk | base | stressed | severe | sell-entry drift (base) |",
             "|---|---|---|---|---|---|---|---|"]
    for h in range(24):
        r = ec["by_hour"][h]
        flag = " **US data**" if h in DRIFT_HOURS else ""
        lines.append(f"| {h:02d}{flag} | {r['n']} | {r['median'] if r['median'] is not None else '-'} | {r['shrunk']} | "
                     f"{r['base']} | {round(r['base'] * 1.5, 2)} | {round(r['base'] * 2, 2)} | {r['sell_entry_drift']} |")
    split = config.RESULTS / "entry_split.json"
    if split.exists():
        sp = json.loads(split.read_text())
        b = sp["buy"]["with_signal_price"]
        lines += ["", "### Buy cost split with MetaQuotes-Demo ticks (pips, fills with a journal signal price)",
                  f"- total n={b['total']['n']}: median {b['total']['median']}, mean {b['total']['mean']}",
                  f"- spread at the fill moment: median {b['spread_at_fill']['median']}, mean {b['spread_at_fill']['mean']}",
                  f"- drift signal -> fill: median {b['drift']['median']}, mean {b['drift']['mean']}",
                  f"- fill vs quote (broker): median {b['fill_vs_quote']['median']}, mean {b['fill_vs_quote']['mean']}",
                  f"- drift, both sides, 13-14 UTC: {sp['drift_both_sides_13-14 UTC']}",
                  f"- drift, both sides, other hours: {sp['drift_both_sides_other hours']}",
                  f"- quoted spread (11 months of ticks): {sp['quoted_spread_overall']}",
                  f"- {sp['excluded_note']}"]
    lines += ["", "## Real-broker stop fills checked against MetaQuotes-Demo M1",
              "| broker | side | exit UTC | level | fill | slip pips | news | check |", "|---|---|---|---|---|---|---|---|"]
    for r in ver:
        lines.append(f"| {r['server']} | {r['side']} | {r['exit_utc']} | {r['level']} | {r['fill']} | {r['slip_pips']} | "
                     f"{r['news'] or '-'} | {r['status']} ({r['detail']}) |")
    fr = cm.stop_slip_frac_all
    at = lambda f: round(f * cm.ref_price / PIP, 1)
    lines += ["", f"Stop-slippage events used (verified, one per event): {len(ev)}",
              f"- all events (every stop, base level): mean {at(np.mean(fr)) if fr else '-'} pips, "
              f"median {at(np.median(fr)) if fr else '-'} pips, max {at(max(fr)) if fr else '-'} pips at the reference price",
              f"- news windows (top quartile): mean {at(np.mean(cm.stop_slip_frac_news)) if fr else '-'} pips",
              "", "## Swap and commission", f"- long {cm.swap_long_points} / short {cm.swap_short_points} points per lot per night, "
              f"triple on python weekday {cm.triple_swap_weekday} (2 = Wednesday)", *[f"- {n}" for n in cm.notes]]
    rt = r_cost_table(cm, bars)
    if rt:
        lines += ["", "## Costs in R at typical stop sizes (ATR(14) median, last 12 months of M1 rebuilt to H1/H4)",
                  "| TF | ATR14 pips | stop | stop pips | stop slip R per losing trade (base / stressed / severe) | "
                  "entry cost R per trade (base / stressed / severe) |", "|---|---|---|---|---|---|"]
        for r in rt:
            lines.append(f"| {r['tf']} | {r['atr14_pips']} | {r['k_atr']:.0f}x ATR | {r['stop_pips']} | "
                         f"{r['slip_R_base']} / {r['slip_R_stressed']} / {r['slip_R_severe']} | "
                         f"{r['entry_R_base']} / {r['entry_R_stressed']} / {r['entry_R_severe']} |")
    (config.RESULTS / "cost_tables.md").write_text("\n".join(lines), encoding="utf-8")
    (config.RESULTS / "cost_model.json").write_text(json.dumps(cm.__dict__, indent=2, default=float))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
