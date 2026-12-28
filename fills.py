"""
One table of every gold position the MT5 terminal logs on this PC can rebuild:
request time, fill time and price, SL/TP and their changes, exit, exit kind and
slippage against the level, plus the signal price where a bot's journal has it.

Read-only. Sources (approved 2026-12-18):
  - logs of C:\\MT5_Master, C:\\MT5_Slave1, C:\\MT5_Slave2, C:\\MT5_Other, C:\\MT5_v2 (files only);
  - logs of C:\\Program Files\\MetaTrader 5: ONLY the lines of Equiti Live, OneRoyal and
    FundedNext accounts, for the stop-slippage tail; every other account there is dropped;
  - journals of v1, v2, v3, another bot (XAUUSD rows), order-flow v2 and the loser demo,
    opened with sqlite mode=ro.

Parsing follows v1_live_report/build.py (copied, not imported), generalised to every
account and broker. A broker-side deal (no request from any terminal) is an SL/TP/stop-out:
it is matched to the open position of the same account, opposite side and volume whose
level it sits on the right side of -- a stop fills at its level or worse, a limit at its
level or better -- so large stop slippage is kept instead of being thrown away.

    python -B fills.py           -> data/fills.csv, results/fills_summary.json
"""
from __future__ import annotations

import csv
import json
import re
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import config

UTC = timezone.utc
LOCAL = ZoneInfo(config.LOCAL_TZ)
TERM_ROOT = Path.home() / "AppData" / "Roaming" / "MetaQuotes" / "Terminal"
PIP = config.PIP

OWN_TERMINALS = {"MT5_Master", "MT5_Slave1", "MT5_Slave2", "MT5_Other", "MT5_v2"}
SHARED_TERMINAL = "MetaTrader 5"                    # C:\Program Files\MetaTrader 5
SHARED_ALLOWED_SERVERS = re.compile(r"^(EquitiBrokerageSC-Live|OneRoyal-Server|FundedNext-Server)", re.I)

LINE = re.compile(r"^\ufeff?\w\w\t\d\t(\d\d:\d\d:\d\d\.\d+)\t(Trades|Network)\t'(\d+)': (.*)$")
AUTH = re.compile(r"^authorized on (\S+(?: \d)?) through")
ENABLED = re.compile(r"^trading has been enabled(, demo account)?")
REQ_OPEN = re.compile(r"^market (buy|sell) ([\d.]+) (\S*XAU\S*)((?: (?:sl|tp): [\d.]+)*)$", re.I)
REQ_CLOSE = re.compile(r"^market (buy|sell) ([\d.]+) (\S*XAU\S*), close #(\d+) (buy|sell) ([\d.]+) \S+ ([\d.]+)$", re.I)
ORDER = re.compile(r"^order #(\d+) (buy|sell) ([\d.]+) / ([\d.]+) (\S*XAU\S*) at (market|[\d.]+) done in ([\d.]+) ms$", re.I)
REQ_PENDING = re.compile(r"^(buy|sell) (limit|stop) ([\d.]+) (\S*XAU\S*) at ([\d.]+)((?: (?:sl|tp): [\d.]+)*)$", re.I)
ORDER_PENDING = re.compile(r"^order #(\d+) (buy|sell) (limit|stop) ([\d.]+) / ([\d.]+) (\S*XAU\S*) at ([\d.]+) done in", re.I)
DEAL = re.compile(r"^deal #(\d+) (buy|sell) ([\d.]+) (\S*XAU\S*) at ([\d.]+) done \(based on order #(\d+)\)$", re.I)
MODIFY = re.compile(r"^modify #(\d+) (buy|sell) ([\d.]+) (\S*XAU\S*).*-> sl: ([\d.]+), tp: ([\d.]+) done in ([\d.]+) ms$", re.I)
STOPOUT = re.compile(r"stop out", re.I)
SL_TP = re.compile(r"(sl|tp): ([\d.]+)")
LEVEL_TOL = 0.06        # $: a stop "better" than its level by more than this is not that stop


def terminal_dirs() -> dict[str, Path]:
    out = {}
    for d in TERM_ROOT.iterdir():
        o = d / "origin.txt"
        if o.exists():
            name = o.read_text(encoding="utf-16").strip().rstrip("\\").split("\\")[-1]
            if name in OWN_TERMINALS or name == SHARED_TERMINAL:
                out[name] = d
    return out


def read_events() -> tuple[list[dict], dict[str, str], dict[str, bool]]:
    events, server_of, demo_of = [], {}, {}
    for name, d in terminal_dirs().items():
        for f in sorted((d / "logs").glob("20*.log")):
            day = datetime.strptime(f.stem, "%Y%m%d")
            for n, raw in enumerate(f.read_text(encoding="utf-16", errors="replace").splitlines()):
                m = LINE.match(raw)
                if not m:
                    continue
                cat, acct, msg = m.group(2), m.group(3), m.group(4)
                if cat == "Network":
                    if a := AUTH.match(msg):
                        server_of[acct] = a.group(1)
                    elif e := ENABLED.match(msg):
                        demo_of[acct] = bool(e.group(1))
                    continue
                hh, mm, ss = m.group(1).split(":")
                sec = float(ss)
                local = day.replace(hour=int(hh), minute=int(mm), second=int(sec),
                                    microsecond=int(round(sec % 1 * 1e6)) % 1_000_000, tzinfo=LOCAL)
                events.append({"t": local.astimezone(UTC), "term": name, "acct": acct, "n": n, "msg": msg})
    # shared terminal: keep only the approved live brokers' accounts
    events = [e for e in events if e["term"] != SHARED_TERMINAL
              or SHARED_ALLOWED_SERVERS.match(server_of.get(e["acct"], ""))]
    events.sort(key=lambda e: (e["t"], e["term"], e["n"]))
    return events, server_of, demo_of


def build_positions(events: list[dict]) -> tuple[dict, list]:
    pending: dict[tuple, list[dict]] = defaultdict(list)
    orders: dict[tuple, dict] = {}
    fills: dict[tuple, dict] = {}
    deals: dict[tuple, dict] = {}
    pend_orders: dict[tuple, dict] = {}        # limit/stop entry orders, filled later by the server
    modifies = []
    for e in events:
        msg, key, acct = e["msg"], (e["term"], e["acct"]), e["acct"]
        if m := REQ_CLOSE.match(msg):
            pending[key].append({"kind": "close", "side": m.group(1), "vol": m.group(2), "t": e["t"],
                                 "pos": int(m.group(4)), "term": e["term"], "acct": acct})
        elif m := REQ_OPEN.match(msg):
            lv = dict(SL_TP.findall(m.group(4)))
            pending[key].append({"kind": "open", "side": m.group(1), "vol": m.group(2), "t": e["t"], "sym": m.group(3),
                                 "sl": float(lv.get("sl", 0)), "tp": float(lv.get("tp", 0)),
                                 "term": e["term"], "acct": acct})
        elif m := REQ_PENDING.match(msg):
            lv = dict(SL_TP.findall(m.group(6)))
            pending[key].append({"kind": "pending", "side": m.group(1), "vol": m.group(3), "t": e["t"],
                                 "sym": m.group(4), "sl": float(lv.get("sl", 0)), "tp": float(lv.get("tp", 0)),
                                 "term": e["term"], "acct": acct, "at": float(m.group(5))})
        elif m := ORDER_PENDING.match(msg):
            oid = (acct, int(m.group(1)))
            q = pending[key]
            for i in range(len(q) - 1, -1, -1):
                r = q[i]
                if r["kind"] == "pending" and r["side"] == m.group(2) and r["vol"] == m.group(4):
                    pend_orders[oid] = q.pop(i)
                    break
        elif m := ORDER.match(msg):
            oid = (acct, int(m.group(1)))
            fills.setdefault(oid, {"t": e["t"], "side": m.group(2), "vol": m.group(3),
                                   "price": None if m.group(6).lower() == "market" else float(m.group(6)),
                                   "ms": float(m.group(7)), "sym": m.group(5)})
            if oid in orders:
                continue
            q = pending[key]
            for i in range(len(q) - 1, -1, -1):
                r = q[i]
                if (r["kind"] != "pending" and r["side"] == m.group(2) and r["vol"] == m.group(3)
                        and (e["t"] - r["t"]).total_seconds() < 300):
                    orders[oid] = q.pop(i)
                    break
        elif m := DEAL.match(msg):
            did = (acct, int(m.group(1)))
            deals.setdefault(did, {"deal": did[1], "acct": acct, "t": e["t"], "side": m.group(2),
                                   "vol": float(m.group(3)), "price": float(m.group(5)), "order": int(m.group(6))})
        elif m := MODIFY.match(msg):
            modifies.append({"t": e["t"], "pos": (acct, int(m.group(1))), "sl": float(m.group(5)), "tp": float(m.group(6))})

    deal_by_order: dict[tuple, dict] = {}
    for d in deals.values():
        deal_by_order.setdefault((d["acct"], d["order"]), d)

    positions: dict[tuple, dict] = {}
    for oid, req in orders.items():
        if req["kind"] != "open":
            continue
        f = fills[oid]
        price = f["price"]
        if price is None:                       # exchange execution: the price is only on the deal line
            d = deal_by_order.get(oid)
            if d is None:
                continue
            price = d["price"]
        positions[oid] = {"acct": oid[0], "pos": oid[1], "term": req["term"], "sym": f["sym"], "side": req["side"],
                          "vol": float(req["vol"]), "req_t": req["t"], "fill_t": f["t"], "fill_ms": f["ms"],
                          "entry": price, "sl0": req["sl"], "tp0": req["tp"], "kind": "market",
                          "levels": [(f["t"], req["sl"], req["tp"])], "exit": None}
    for oid, req in pend_orders.items():        # a limit/stop entry opens a position when its deal arrives
        d = deal_by_order.get(oid)
        if d is None or d["side"] != req["side"]:
            continue
        positions[oid] = {"acct": oid[0], "pos": oid[1], "term": req["term"], "sym": req["sym"], "side": req["side"],
                          "vol": float(req["vol"]), "req_t": req["t"], "fill_t": d["t"], "fill_ms": None,
                          "entry": d["price"], "sl0": req["sl"], "tp0": req["tp"], "kind": "pending",
                          "levels": [(d["t"], req["sl"], req["tp"])], "exit": None}
    for mo in sorted(modifies, key=lambda x: x["t"]):
        if (p := positions.get(mo["pos"])) is not None:
            p["levels"].append((mo["t"], mo["sl"], mo["tp"]))

    close_orders = {oid: req for oid, req in orders.items() if req["kind"] == "close"}
    known = set(orders) | set(fills) | set(pend_orders)
    unmatched = []
    for d in sorted(deals.values(), key=lambda x: x["t"]):
        oid = (d["acct"], d["order"])
        if oid in close_orders:
            req = close_orders[oid]
            p = positions.get((d["acct"], req["pos"]))
            if p and p["exit"] is None:
                p["exit"] = {"t": d["t"], "price": d["price"], "how": "request", "level": None, "slip_pips": None,
                             "req_t": req["t"]}
            continue
        if oid in known:
            continue
        best = None
        for p in positions.values():
            if (p["exit"] is not None or p["acct"] != d["acct"] or p["side"] == d["side"]
                    or abs(p["vol"] - d["vol"]) > 1e-9 or p["fill_t"] > d["t"]):
                continue
            sl = tp = 0.0
            for t, s, tpp in p["levels"]:
                if t <= d["t"]:
                    sl, tp = s, tpp
            long = p["side"] == "buy"
            for kind, lvl in (("SL", sl), ("TP", tp)):
                if not lvl:
                    continue
                # adverse > 0: filled worse than the level (a long exits at the bid, a short at the ask)
                adverse = (lvl - d["price"]) if long else (d["price"] - lvl)
                if kind == "SL" and adverse < -LEVEL_TOL:   # a stop fills at its level or worse
                    continue
                if kind == "TP" and adverse > LEVEL_TOL:    # a limit fills at its level or better
                    continue
                score = (abs(adverse), p["fill_t"])
                if best is None or score < best[0]:
                    best = (score, p, kind, lvl, adverse)
        if best is None:
            unmatched.append(d)
            continue
        _, p, kind, lvl, adverse = best
        if kind == "SL" and len(p["levels"]) > 1 and lvl != p["sl0"]:
            kind = "SL (moved)"
        p["exit"] = {"t": d["t"], "price": d["price"], "how": kind, "level": lvl,
                     "slip_pips": round(adverse / PIP, 2), "req_t": None}
    return positions, unmatched


# ------------------------------------------------------------------ signal prices from journals
PRICE_RE = re.compile(r"(?:price|entry)=([\d.]+)")


def journal_signals() -> dict[int, dict]:
    """order ticket -> {system, signal_price, decided_utc, bar_id} (+ bid/ask for the loser demo)."""
    out: dict[int, dict] = {}
    jdbs = {"v1": "ichimoku_trading_system/ichimoku_journal.db", "v2": "ichimoku_trading_system_v2/ichimoku_journal.db",
            "v3": "ichimoku_trading_system_v3/ichimoku_journal.db",
            "orderflow_v2": "orderflow_trading_system_v2/orderflow_journal.db"}
    for system, rel in jdbs.items():
        p = config.SOURCE / rel
        if not p.exists():
            continue
        con = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
        for bar_id, intent, oid, logged in con.execute(
                "select bar_id, intent_json, order_id, logged_at_utc from journal "
                "where order_id is not null and order_id != '' and bar_id like 'XAUUSD%'"):
            reason = json.loads(intent).get("reason", "")
            m = PRICE_RE.findall(reason)
            out[int(oid)] = {"system": system, "signal_price": float(m[-1]) if m else None,
                             "decided_utc": logged, "bar_id": bar_id}
        con.close()
    p = config.SOURCE / "experiments/loser/live/journal.db"
    if p.exists():
        con = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
        for bar_id, logged, bid, ask, tk in con.execute(
                "select bar_id, logged_utc, bid, ask, order_ticket from decisions where order_ticket is not null"):
            out[int(tk)] = {"system": "loser", "signal_price": None, "decided_utc": logged, "bar_id": bar_id,
                            "bid_at_decision": bid, "ask_at_decision": ask}
        con.close()
    return out


def account_kind(server: str) -> str:
    """demo / prop / real, from the server name (older logs omit the 'demo account' note)."""
    s = server.lower()
    if "demo" in s:
        return "demo"
    if "fundednext" in s:
        return "prop"
    return "real"


def account_labels(counts: dict, server_of: dict) -> dict:
    """Account number -> "<server> #k", k by position count (most first), so no number reaches results/."""
    out, seen = {}, {}
    for a in sorted(counts, key=lambda a: (server_of.get(a, "?"), -counts[a], a)):
        s = server_of.get(a, "?")
        seen[s] = seen.get(s, 0) + 1
        out[a] = f"{s} #{seen[s]}"
    return out


def iso_ms(t: datetime | None) -> str:
    return t.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] if t else ""


def main() -> None:
    events, server_of, demo_of = read_events()
    positions, unmatched = build_positions(events)
    sig = journal_signals()
    rows = []
    for (acct, pos), p in sorted(positions.items(), key=lambda kv: kv[1]["fill_t"]):
        s = sig.get(pos, {})
        e = p["exit"] or {}
        long = p["side"] == "buy"
        sp = s.get("signal_price")
        rows.append({
            "acct": acct, "server": server_of.get(acct, "?"), "kind": account_kind(server_of.get(acct, "?")),
            "term": p["term"], "symbol": p["sym"], "pos": pos, "side": p["side"], "vol": p["vol"],
            "system": s.get("system", ""), "bar_id": s.get("bar_id", ""), "decided_utc": s.get("decided_utc", ""),
            "req_utc": iso_ms(p["req_t"]), "fill_utc": iso_ms(p["fill_t"]), "fill_ms": p["fill_ms"],
            "signal_price": sp if sp is not None else "", "entry": p["entry"],
            "entry_vs_signal_pips": round(((p["entry"] - sp) if long else (sp - p["entry"])) / PIP, 2) if sp else "",
            "bid_at_decision": s.get("bid_at_decision", ""), "ask_at_decision": s.get("ask_at_decision", ""),
            "sl0": p["sl0"], "tp0": p["tp0"], "sl_changes": len(p["levels"]) - 1,
            "exit_utc": iso_ms(e.get("t")), "exit_price": e.get("price", ""), "exit_how": e.get("how", "open/unknown"),
            "exit_level": e.get("level") or "", "exit_slip_pips": e.get("slip_pips") if e.get("slip_pips") is not None else "",
            "exit_req_utc": iso_ms(e.get("req_t")), "entry_kind": p["kind"],
        })
    config.DATA.mkdir(exist_ok=True)
    with open(config.DATA / "fills.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    counts = {a: sum(r["acct"] == a for r in rows) for a in {r["acct"] for r in rows}}
    label = account_labels(counts, server_of)           # data/fills.csv (git-ignored) keeps the numbers
    summary = {"positions": len(rows), "unmatched_broker_deals": len(unmatched),
               "accounts": {label[a]: {"server": server_of.get(a, "?"), "kind": account_kind(server_of.get(a, "?")),
                                       "positions": counts[a]}
                            for a in sorted(counts, key=lambda a: label[a])}}
    config.RESULTS.mkdir(exist_ok=True)
    (config.RESULTS / "fills_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
