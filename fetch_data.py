"""
Read-only market-data pull from an MT5 terminal that is ALREADY running.

Rules (user, 2026-12-18):
  - allow-list only: C:\\MT5_Master and C:\\MT5_v2 for data, C:\\MT5_JM_Demo for specs.
    Slave1, Slave2, Other, Program Files and anything else are refused;
  - the terminal must already be running (initialize() would launch it); attach by path
    ONLY: no login, password or server, so the account the bots use can never change;
  - the logged-in account must be DEMO, else disconnect and stop;
  - order_send / order_check are replaced by a function that raises: this module never trades;
  - "Max bars in chart" is read and reported, never changed;
  - never restart, close or reconfigure the terminal: mt5.shutdown() only closes this
    Python client's own connection to a terminal it did not start;
  - big pulls (bars, ticks) run only while gold is closed (weekend), unless
    --allow-market-hours; they go in chunks with a pause, and stop if the decision lag of
    a bot on that terminal (v1's journal) gets worse than before the pull.

    python -B fetch_data.py --what bots                # who is running / which terminal each bot uses
    python -B fetch_data.py --what specs               # symbol + account + terminal spec (small)
    python -B fetch_data.py --what sample              # small pipeline check: recent H1 + M1 around real stop fills
    python -B fetch_data.py --what bars                # M1..D1 from 2004 (weekend only)  -> data/bars_<tf>.npz
    python -B fetch_data.py --what ticks --from 2026-01-26 --to 2026-12-18   (weekend only)
"""
from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import config
from timeutil import server_to_utc, utc_to_server

UTC = timezone.utc
BAR_FIELDS = ("time", "open", "high", "low", "close", "tick_volume", "spread", "real_volume")
ALLOWED = {r"c:\mt5_master\terminal64.exe": "data", r"c:\mt5_v2\terminal64.exe": "data",
           r"c:\mt5_jm_demo\terminal64.exe": "specs"}
PAUSE_S = 3.0
V1_JOURNAL = config.SOURCE / "ichimoku_trading_system" / "ichimoku_journal.db"


# ------------------------------------------------------------------ safety
def running_terminals() -> list[str]:
    cmd = ["powershell", "-NoProfile", "-Command",
           "Get-CimInstance Win32_Process -Filter \"Name='terminal64.exe'\" | ForEach-Object { $_.ExecutablePath }"]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout
    return [ln.strip() for ln in out.splitlines() if ln.strip()]


def _norm(p: str) -> str:
    return str(Path(p)).lower().replace("/", "\\")


def check_terminal_path(path: str, purpose: str) -> None:
    role = ALLOWED.get(_norm(path))
    if role is None:
        raise SystemExit(f"refusing terminal {path!r}: not on GoldCore's allow-list {sorted(ALLOWED)}")
    if purpose != "specs" and role == "specs":
        raise SystemExit(f"terminal {path!r} is approved for specs only")
    if _norm(path) not in {_norm(p) for p in running_terminals()}:
        raise SystemExit(f"terminal {path!r} is not running; it must be started by the user (attaching would launch it)")


def _no_trading(*_a, **_k):
    raise RuntimeError("GoldCore fetch_data never trades")


def attach(path: str, purpose: str):
    check_terminal_path(path, purpose)
    import MetaTrader5 as mt5
    mt5.order_send = _no_trading
    mt5.order_check = _no_trading
    if not mt5.initialize(path=path):            # path only: no login / password / server
        raise SystemExit(f"MT5 initialize failed: {mt5.last_error()}")
    acc = mt5.account_info()
    if acc is None or acc.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
        mt5.shutdown()
        raise SystemExit("refusing: the logged-in account is not a DEMO account")
    ti = mt5.terminal_info()
    print(f"attached read-only: {path} | demo account on {acc.server} (number not shown) | maxbars {ti.maxbars}")
    return mt5, acc, ti


def market_closed_now() -> bool:
    """Gold trades Mon 01:00 -> Sat 00:00 server time (server clock: see timeutil.py)."""
    s = datetime.fromtimestamp(int(utc_to_server(int(time.time()))), UTC)
    return s.weekday() in (5, 6) or (s.weekday() == 0 and s.hour < 1)


# ------------------------------------------------------------------ bots
def v1_lags(since_utc: datetime) -> list[float]:
    """Seconds from bar close to v1's decision, for decisions logged since `since_utc`."""
    if not V1_JOURNAL.exists():
        return []
    con = sqlite3.connect(f"file:{V1_JOURNAL.as_posix()}?mode=ro", uri=True)
    rows = con.execute("select bar_id, logged_at_utc from journal where logged_at_utc >= ?",
                       (since_utc.isoformat(),)).fetchall()
    con.close()
    lags = []
    for bar_id, logged in rows:
        close_utc = int(server_to_utc(int(bar_id.rsplit("-", 1)[1]) + 60))   # bar open (server) + 1 min
        lags.append(datetime.fromisoformat(logged).timestamp() - close_utc)
    return lags


class LagGuard:
    """Stop the pull if v1 (the bot that trades through C:\\MT5_Master) decides later than before."""

    def __init__(self) -> None:
        self.start = datetime.now(UTC)
        base = v1_lags(self.start - timedelta(hours=3))
        self.base_p95 = float(np.percentile(base, 95)) if len(base) >= 20 else None
        print(f"lag guard: v1 baseline p95 = {self.base_p95 if self.base_p95 is not None else 'n/a (no recent decisions)'} s")

    def ok(self) -> bool:
        now = v1_lags(self.start)
        if not now:
            return True
        limit = max(5.0, (self.base_p95 or 0.0) + 2.0)
        worst = max(now)
        if worst > limit:
            print(f"lag guard: v1 decided {worst:.1f}s after bar close (limit {limit:.1f}s) -> stopping the pull")
            return False
        return True


def list_bots() -> None:
    cmd = ["powershell", "-NoProfile", "-Command",
           "Get-CimInstance Win32_Process -Filter \"Name='python.exe' OR Name='pythonw.exe'\" | "
           "ForEach-Object { '{0}|{1}|{2}' -f $_.ProcessId, $_.CreationDate.ToString('u'), $_.CommandLine }"]
    procs = [ln.split("|", 2) for ln in subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.splitlines() if ln.strip()]
    print("python processes:")
    for pid, created, cl in procs:
        print(f"  pid {pid:>6}  started {created}  {cl.strip()}")
    print("terminals running:", running_terminals())
    print("bot folders -> configured terminal (path lines of .env only) and last log write:")
    roots = [p for p in config.SOURCE.iterdir() if p.is_dir() and p.name not in (".venv", "goldcore")]
    for r in roots:
        env = r / ".env"
        term = ""
        if env.exists():
            for line in env.read_text(encoding="utf-8", errors="ignore").splitlines():
                val = line.split("=", 1)[-1].strip().strip('"')
                if "mt5_" in val.lower() and ("/" in val or "\\" in val):      # the terminal path line only
                    term = val
                    break
        logs = sorted((p for p in r.glob("**/*.log") if ".venv" not in p.parts), key=lambda p: p.stat().st_mtime)
        last = datetime.fromtimestamp(logs[-1].stat().st_mtime).strftime("%Y-%m-%d %H:%M") if logs else "-"
        print(f"  {r.name:<32} terminal={term or '?':<22} last log {last}")


# ------------------------------------------------------------------ pulls
def year_chunks(a: datetime, b: datetime, months: int = 12):
    t = a
    while t < b:
        m = t.month - 1 + months
        nxt = datetime(t.year + m // 12, m % 12 + 1, 1, tzinfo=UTC)
        yield t, min(nxt, b)
        t = nxt


def pull_bars(mt5, symbol: str, tf: str, start: datetime, end: datetime, guard: LagGuard | None) -> np.ndarray:
    code = getattr(mt5, f"TIMEFRAME_{tf}")
    months = 1 if tf == "M1" else (3 if tf in ("M5", "M15") else 12)
    chunks = []
    for a, b in year_chunks(start, end, months):
        r = mt5.copy_rates_range(symbol, code, a, b)
        if r is not None and len(r):
            chunks.append(r)
        time.sleep(PAUSE_S if len(chunks) else 0.2)
        if guard is not None and not guard.ok():
            raise SystemExit("stopped by the lag guard")
    if not chunks:
        return np.zeros(0)
    arr = np.concatenate(chunks)
    _, keep = np.unique(arr["time"], return_index=True)
    return arr[keep]


def do_specs(mt5, acc, ti, symbol: str) -> None:
    si = mt5.symbol_info(symbol)
    if si is None:
        raise SystemExit(f"symbol {symbol} not found: {mt5.last_error()}")
    keep = ("name", "digits", "point", "spread", "spread_float", "trade_contract_size", "trade_tick_value",
            "trade_tick_size", "volume_min", "volume_step", "volume_max", "trade_stops_level", "trade_freeze_level",
            "swap_mode", "swap_long", "swap_short", "swap_rollover3days", "trade_calc_mode", "trade_exemode",
            "filling_mode", "currency_profit", "currency_margin", "margin_initial", "path", "description")
    spec = {k: getattr(si, k) for k in keep if hasattr(si, k)}
    spec["account"] = {"server": acc.server, "company": acc.company, "leverage": acc.leverage,
                       "currency": acc.currency, "margin_mode": acc.margin_mode, "trade_mode": "demo"}
    spec["terminal"] = {"maxbars": ti.maxbars, "build": ti.build, "path": ti.path}
    tick = mt5.symbol_info_tick(symbol)
    spec["tick_now"] = {"server_time": tick.time, "bid": tick.bid, "ask": tick.ask,
                        "server_minus_utc_h": round((tick.time - time.time()) / 3600, 2)}
    # commission, fees and swap actually charged: this account's own XAUUSD deals (read-only history)
    deals = mt5.history_deals_get(datetime.now(UTC) - timedelta(days=120), datetime.now(UTC) + timedelta(days=1))
    gold = [d for d in (deals or []) if d.symbol == symbol]
    spec["deal_history_120d"] = {
        "deals": len(gold), "lots": round(sum(d.volume for d in gold), 2),
        "commission_total": round(sum(d.commission for d in gold), 2), "fee_total": round(sum(d.fee for d in gold), 2),
        "swap_total": round(sum(d.swap for d in gold), 2),
        "deals_with_commission": sum(1 for d in gold if d.commission != 0)}
    spec["pulled_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
    out = config.DATA / f"specs_{acc.server}_{symbol}.json".replace(" ", "_")
    out.write_text(json.dumps(spec, indent=2))
    print(json.dumps(spec, indent=2))


def save_bars(arr: np.ndarray, name: str) -> None:
    np.savez_compressed(config.DATA / name, **{f: arr[f] for f in BAR_FIELDS})


def do_sample(mt5, symbol: str, guard: LagGuard) -> None:
    """Small requests only: last 30 days of H1, and M1/M15 windows around the real-broker stop fills."""
    now = datetime.now(UTC) + timedelta(days=1)
    h1 = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_H1, now - timedelta(days=31), now)
    print(f"H1 sample: {0 if h1 is None else len(h1)} bars")
    fills = [r for r in csv.DictReader(open(config.DATA / "fills.csv", encoding="utf-8"))
             if r["kind"] != "demo" and r["exit_how"].startswith("SL")]
    m1, m15 = [], []
    for r in fills:
        t = datetime.strptime(r["exit_utc"][:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
        s = datetime.fromtimestamp(int(utc_to_server(int(t.timestamp()))), UTC)
        for tf, lst in ((mt5.TIMEFRAME_M1, m1), (mt5.TIMEFRAME_M15, m15)):
            x = mt5.copy_rates_range(symbol, tf, s - timedelta(hours=3), s + timedelta(hours=1))
            if x is not None and len(x):
                lst.append(x)
        time.sleep(0.5)
        if not guard.ok():
            raise SystemExit("stopped by the lag guard")
    for name, lst in (("sample_M1_stops.npz", m1), ("sample_M15_stops.npz", m15)):
        if lst:
            arr = np.concatenate(lst)
            _, k = np.unique(arr["time"], return_index=True)
            save_bars(arr[k], name)
            print(f"{name}: {len(k)} bars")


def do_bars(mt5, symbol: str, tfs: list[str], guard: LagGuard) -> None:
    start = datetime.strptime(config.HISTORY_FROM, "%Y-%m-%d").replace(tzinfo=UTC)
    end = datetime.now(UTC) + timedelta(days=1)
    for tf in tfs:
        t0 = time.time()
        arr = pull_bars(mt5, symbol, tf, start, end, guard)
        if len(arr) > 1:
            arr = arr[:-1]                     # the last bar may still be forming
        save_bars(arr, f"bars_{tf}.npz")
        first = datetime.fromtimestamp(int(arr["time"][0]), UTC) if len(arr) else None
        last = datetime.fromtimestamp(int(arr["time"][-1]), UTC) if len(arr) else None
        print(f"{tf:>3}: {len(arr):>9,} bars  {first} -> {last} (server clock)  {time.time() - t0:.0f}s", flush=True)


def do_ticks(mt5, symbol: str, day_from: str, day_to: str, windows: list[tuple[int, int]], guard: LagGuard) -> None:
    """Per server-minute quoted-spread stats for every day, plus raw ticks inside `windows`
    (server-epoch ms ranges around known fills)."""
    d = datetime.strptime(day_from, "%Y-%m-%d").replace(tzinfo=UTC)
    end = datetime.strptime(day_to, "%Y-%m-%d").replace(tzinfo=UTC)
    mins, raw, failed = [], [], []
    win = np.array(sorted(windows), dtype=np.int64).reshape(-1, 2)
    while d <= end:
        if d.weekday() < 5:
            tk = None
            for attempt in range(4):                 # the terminal can answer None while busy: wait, retry
                tk = mt5.copy_ticks_range(symbol, d, d + timedelta(days=1), mt5.COPY_TICKS_INFO)
                if tk is not None:
                    break
                print(f"  {d:%Y-%m-%d}: no answer ({mt5.last_error()}), retry {attempt + 1}", flush=True)
                time.sleep(15)
            if tk is None:
                failed.append(f"{d:%Y-%m-%d}")
            if tk is not None and len(tk):
                msc = tk["time_msc"].astype(np.int64)
                bid = np.round(tk["bid"] / config.POINT).astype(np.int64)
                ask = np.round(tk["ask"] / config.POINT).astype(np.int64)
                ok = (bid > 0) & (ask >= bid)
                msc, bid, ask = msc[ok], bid[ok], ask[ok]
                spr = ask - bid
                minute = msc // 60000
                sec = (msc // 1000) % 60
                um, inv = np.unique(minute, return_inverse=True)
                n = np.bincount(inv)
                mean = np.bincount(inv, weights=spr) / n
                mx = np.zeros(len(um), dtype=np.int64)
                np.maximum.at(mx, inv, spr)
                mn = np.full(len(um), 1 << 30, dtype=np.int64)
                np.minimum.at(mn, inv, spr)
                first = spr[np.r_[0, np.flatnonzero(np.diff(inv)) + 1]]
                early = sec < 3                                   # seconds 0-2: when bar-close orders fire
                ne = np.bincount(inv[early], minlength=len(um))
                me = np.bincount(inv[early], weights=spr[early], minlength=len(um)) / np.maximum(ne, 1)
                mins.append(np.rec.fromarrays([um * 60, n, mean, mn, mx, first, ne, me],
                                              names="minute,n,mean,min,max,first,n_early,mean_early"))
                if len(win):
                    lo = np.searchsorted(win[:, 1], msc, side="left")
                    inside = (lo < len(win)) & (win[np.minimum(lo, len(win) - 1), 0] <= msc)
                    if inside.any():
                        raw.append(np.rec.fromarrays([msc[inside], bid[inside], ask[inside]], names="msc,bid,ask"))
                print(f"  {d:%Y-%m-%d}: {len(msc):>8,} ticks", flush=True)
            time.sleep(PAUSE_S)
            if not guard.ok():
                break
        d += timedelta(days=1)
    if mins:
        m = np.concatenate(mins)
        np.savez_compressed(config.DATA / "spread_minutes.npz", **{k: m[k] for k in m.dtype.names})
    if raw:
        r = np.concatenate(raw)
        np.savez_compressed(config.DATA / "ticks_near_fills.npz", msc=r["msc"], bid=r["bid"], ask=r["ask"])
    print(f"minutes: {sum(len(x) for x in mins):,}; raw ticks near fills: {sum(len(x) for x in raw):,}")
    print(f"days with no answer after retries: {len(failed)} {failed}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--terminal", default=config.DATA_TERMINAL)
    ap.add_argument("--symbol", default=config.SYMBOL)
    ap.add_argument("--what", choices=["bots", "specs", "sample", "bars", "ticks"], required=True)
    ap.add_argument("--tf", nargs="*", default=list(config.TIMEFRAMES))
    ap.add_argument("--from", dest="day_from")
    ap.add_argument("--to", dest="day_to")
    ap.add_argument("--windows", help=".npy of [start_ms, end_ms] server-epoch windows for raw ticks")
    ap.add_argument("--allow-market-hours", action="store_true", help="run a big pull while gold is trading")
    args = ap.parse_args()
    if args.what == "bots":
        list_bots()
        return
    if args.what in ("bars", "ticks") and not market_closed_now() and not args.allow_market_hours:
        raise SystemExit("big pulls run only while gold is closed (Fri 22:00 UTC -> Sun 22:00 UTC)")
    config.DATA.mkdir(exist_ok=True)
    mt5, acc, ti = attach(args.terminal, "specs" if args.what == "specs" else "data")
    try:
        if not mt5.symbol_select(args.symbol, True):
            raise SystemExit(f"cannot select {args.symbol}")
        if args.what == "specs":
            do_specs(mt5, acc, ti, args.symbol)
            return
        guard = LagGuard()
        if args.what == "sample":
            do_sample(mt5, args.symbol, guard)
        elif args.what == "bars":
            do_bars(mt5, args.symbol, args.tf, guard)
        else:
            w = np.load(args.windows).tolist() if args.windows else []
            do_ticks(mt5, args.symbol, args.day_from, args.day_to, [tuple(x) for x in w], guard)
    finally:
        mt5.shutdown()            # closes only this client's connection; the terminal keeps running


if __name__ == "__main__":
    main()
