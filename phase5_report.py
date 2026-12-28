"""
Phase 5: the figures and the generated tables of REPORT.md.

REPORT.md's prose is written by hand. Every table in it sits between a pair of markers
    <!-- gen:NAME -->  ...  <!-- /gen:NAME -->
and is rebuilt here from the result files, so the numbers always match the runs:
    best_by_tf   best no-filter configuration per strategy x timeframe (Phase 2)
    candidates   the Phase 4 rule table of the two S1 H4 candidates
    risk         the Phase 3 risk simulations (fractional lots, stressed costs, caps on)
    capital      the capital table at today's volatility
    all          every strategy x timeframe x filter combination tried in Phase 2 (289)

Figures (results/figures/, light background, static PNG):
    equity_candidates.png   cumulative net R of the two candidates, and their walk-forward
    equity_h4.png           the best H4 configuration of each strategy
    edge_vs_costs.png       R per trade before and after costs, best config per strategy x timeframe

    python -B phase5_report.py
"""
from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

import config
import data
import validate as V
from candidates import CANDIDATES, YEARS_DEV_VAL, trades
from phase2_report import load, num, screen
from run_phase4 import WF, WF_GRID

OUT = config.RESULTS
FIG = OUT / "figures"
REPORT = config.ROOT / "REPORT.md"
UTC = timezone.utc

# reference palette (dataviz skill), light mode: categorical slots in fixed order, chrome inks
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
INK, INK2, GRID, AXIS, SURFACE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
SHADE = "#f3f3f3"
TF_ORDER = {"M5": 0, "M15": 1, "H1": 2, "H4": 3}
STRATS = ("S1", "S2", "S3", "S4a", "S4b", "S5")


# ------------------------------------------------------------------ numbers
def trades_npz(cid: str, level: str = "stressed") -> dict:
    z = np.load(OUT / "trades" / "phase2" / f"{cid}__{level}.npz")
    o = np.argsort(z["exit_tu"])
    return {k: z[k][o] for k in ("entry_tu", "exit_tu", "r_net", "r_gross")}


def at_half_pct(r: np.ndarray) -> tuple[float, float]:
    """(CAGR %, max DD %) at 0.5% risk per trade, fixed-fractional, over the dev+val years."""
    if not len(r):
        return 0.0, 0.0
    dd, fin = V.max_drawdowns(r[None, :], 0.5)
    cagr = (fin[0] ** (1 / YEARS_DEV_VAL) - 1) * 100 if fin[0] > 0 else -100.0
    return float(cagr), float(100 * dd[0])


def fails(m, cid, dd_pct) -> list[str]:
    """The Phase 2 screen, with its 30 R drawdown proxy replaced by the real drawdown at 0.5% risk."""
    _, why = screen(m, cid)
    why = [w for w in why if w != "DD>30R"]
    if dd_pct > 15:
        why.append("DD>15%")
    return why


def best_no_filter(combos, m) -> dict[tuple[str, str], str]:
    best = {}
    for cid, c in combos.items():
        if c["filters"] != "none":
            continue
        k = (c["strategy"], c["tf"])
        e = num(m.get((cid, "stressed", "dev+val")), "exp_r", -9)
        if k not in best or e > num(m.get((best[k], "stressed", "dev+val")), "exp_r", -9):
            best[k] = cid
    return best


def fmt(x, nd=3, sign=True):
    if x is None:
        return "-"
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


# ------------------------------------------------------------------ tables
def table_all(combos, m) -> str:
    L = ["| combination | trades | win % | avg win / loss R | net R per trade | PF | CI 95% (net) | CAGR at 0.5% | max DD at 0.5% | net R base | fails |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    order = sorted(combos, key=lambda c: (STRATS.index(combos[c]["strategy"]), TF_ORDER[combos[c]["tf"]], c))
    for cid in order:
        s, b = m.get((cid, "stressed", "dev+val")), m.get((cid, "base", "dev+val"))
        cagr, dd = at_half_pct(trades_npz(cid)["r_net"])
        why = fails(m, cid, dd)
        L.append(f"| {cid} | {int(num(s, 'trades', 0))} | {fmt(num(s, 'win_pct'), 1, False)} | "
                 f"{fmt(num(s, 'avg_win_r'), 2)} / {fmt(num(s, 'avg_loss_r'), 2)} | {fmt(num(s, 'exp_r'))} | "
                 f"{fmt(num(s, 'pf'), 2, False)} | {fmt(num(s, 'ci_lo'))} .. {fmt(num(s, 'ci_hi'))} | {cagr:+.1f}% | {dd:.1f}% | "
                 f"{fmt(num(b, 'exp_r'))} | {', '.join(why) if why else 'passes the screen'} |")
    return "\n".join(L)


def table_best(combos, m, best) -> str:
    L = ["| strategy | timeframe | best setup (no filter) | trades | R per trade before costs | R per trade after costs | CI 95% | PF | CAGR at 0.5% | max DD at 0.5% |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for (st, tf), cid in sorted(best.items(), key=lambda kv: (STRATS.index(kv[0][0]), TF_ORDER[kv[0][1]])):
        s = m[(cid, "stressed", "dev+val")]
        cagr, dd = at_half_pct(trades_npz(cid)["r_net"])
        setup = re.sub(rf"^{st}_{tf}_?|_none$", "", cid) or "-"
        L.append(f"| {st} | {tf} | {setup} | {int(num(s, 'trades'))} | {fmt(num(s, 'gross_r'))} | **{fmt(num(s, 'exp_r'))}** | "
                 f"{fmt(num(s, 'ci_lo'))} .. {fmt(num(s, 'ci_hi'))} | {fmt(num(s, 'pf'), 2, False)} | {cagr:+.1f}% | {dd:.1f}% |")
    return "\n".join(L)


def table_candidates() -> str:
    res = json.loads((OUT / "phase4_result.json").read_text(encoding="utf-8"))
    cands = res["candidates"]
    keys = list(cands)
    L = ["| rule | " + " | ".join(f"{k}: {cands[k]['combo']}" for k in keys) + " |", "|---|" + "---|" * len(keys)]
    for i, rule in enumerate(cands[keys[0]]["rules"]):
        cells = [f"{'pass' if cands[k]['rules'][i]['pass'] else '**FAIL**'}: {cands[k]['rules'][i]['value']}" for k in keys]
        L.append(f"| {rule['rule']} | " + " | ".join(cells) + " |")
    L.append("| R10 holdout, once, net > 0 at base | " + " | ".join("not run (closed)" for _ in keys) + " |")
    return "\n".join(L)


def table_risk() -> str:
    rows = [r for r in csv.DictReader(open(OUT / "phase3_risk.csv", encoding="utf-8"))
            if r["lots"] == "fractional" and r["level"] == "stressed" and r["caps"] == "on"]
    L = ["| candidate | risk per trade | trades | CAGR | max drawdown | money after 16 years | drawdown kill |",
         "|---|---|---|---|---|---|---|"]
    for r in rows:
        killed = datetime.fromtimestamp(int(r["killed_at"]), UTC).strftime("hit %Y-%m-%d, trading stopped") if r["killed_at"] else "not hit"
        L.append(f"| {r['candidate']} | {r['risk_pct']}% | {r['trades']} | {float(r['cagr_pct']):+.2f}% | {float(r['max_dd_pct']):.1f}% | "
                 f"x {float(r['multiple']):.2f} | {killed} |")
    return "\n".join(L)


def table_capital() -> str:
    rows = [r for r in csv.DictReader(open(OUT / "capital_table.csv", encoding="utf-8")) if r["sample"] == "volatility now"
            and abs(float(r["price"]) - 4008.77) < 0.01]
    L = ["| candidate | risk per trade | 95% of trades takeable from | half of trades takeable from | every trade takeable from | lots use >= 90% of the target risk from | typical stop (median / 95th pct) |",
         "|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['candidate']} | {r['risk_pct']}% | **${int(r['balance_95']):,}** | ${int(r['balance_50']):,} | "
                 f"${int(r['balance_100']):,} | ${int(r['balance_90use']):,} | {float(r['sl_pips_median']):.0f} / {float(r['sl_pips_p95']):.0f} pips |")
    return "\n".join(L)


# ------------------------------------------------------------------ figures
def _style(ax) -> None:
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=INK2, labelsize=9, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _dates(tu) -> np.ndarray:
    return np.array([datetime.fromtimestamp(int(t), UTC) for t in tu])


def _end_labels(ax, ends: list[tuple[float, str, str, object]], x, min_gap: float) -> None:
    """A dot at each line's end in the series colour, and its label in text ink to the right,
    nudged apart vertically so labels never overlap."""
    ends = sorted(ends, key=lambda e: e[0])
    ys = [e[0] for e in ends]
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + min_gap)
    for (y0, text, color, x_end), y in zip(ends, ys):
        ax.plot([x_end], [y0], "o", color=color, markersize=5, markeredgecolor=SURFACE, markeredgewidth=1, zorder=5)
        ax.text(x, y, text, fontsize=9, color=INK, va="center", ha="left")


def _year_ticks(ax, first: int, step: int) -> None:
    """Year ticks that stop at 2024: the axis room on the right is for labels, not for holdout years."""
    ax.set_xticks([datetime(y, 1, 1, tzinfo=UTC) for y in range(first, 2025, step)])
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))


def _curve(ax, tr: dict, color: str, label: str):
    d = _dates(np.r_[data.DEV_UTC, tr["exit_tu"]])
    y = np.r_[0.0, np.cumsum(tr["r_net"])]
    ax.plot(d, y, color=color, linewidth=1.6, label=label, solid_capstyle="round")
    return d[-1], y[-1]


def fig_candidates() -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), dpi=150, gridspec_kw={"width_ratios": [1.25, 1]})
    fig.patch.set_facecolor(SURFACE)
    ax, ax2 = axes
    for a in axes:
        _style(a)
        a.axhline(0, color=AXIS, linewidth=0.9)
    ax.axvspan(_dates([data.VAL_UTC])[0], _dates([data.HOLDOUT_UTC])[0], color=SHADE, zorder=0)
    ax.text(_dates([data.VAL_UTC + 40 * 86400])[0], 0.97, "validation", transform=ax.get_xaxis_transform(),
            fontsize=8.5, color=INK2, va="top")
    ends, ends2 = [], []
    for (key, c), color in zip(CANDIDATES.items(), SLOTS):
        tr = trades(key, "stressed")
        tr = {"exit_tu": np.array(sorted(t["exit_tu"] for t in tr)),
              "r_net": np.array([t["r_net"] for t in sorted(tr, key=lambda t: t["exit_tu"])])}
        name = f"{key}: Donchian 55" + (" + D1 trend" if c["filters"] else "")
        x, y = _curve(ax, tr, color, name)
        ends.append((y, f"{key} {y:+.0f}R", color, x))
        cfg = {f"N{n}-{ex}": trades(key, "stressed", n=n, exit_mode=ex) for n, ex in WF_GRID}
        _, oos = V.walk_forward(cfg, end_utc=data.HOLDOUT_UTC, **WF)
        oos = sorted(oos, key=lambda t: t["exit_tu"])
        d = _dates(np.r_[V.year_utc(WF["first_test_year"]), [t["exit_tu"] for t in oos]])
        yy = np.r_[0.0, np.cumsum([t["r_net"] for t in oos])]
        ax2.plot(d, yy, color=color, linewidth=1.6, label=name)
        ends2.append((yy[-1], f"{key} {yy[-1]:+.0f}R", color, d[-1]))
    xend = _dates([data.HOLDOUT_UTC + 60 * 86400])[0]
    _end_labels(ax, ends, xend, 4.0)
    _end_labels(ax2, ends2, xend, 3.0)
    ax.set_title("2008 to Feb 2024, stressed costs", fontsize=10.5, color=INK, loc="left")
    ax2.set_title("Walk-forward, re-optimised each year (out of sample)", fontsize=10.5, color=INK, loc="left")
    ax.set_ylabel("cumulative net result (R)", fontsize=9.5, color=INK2)
    _year_ticks(ax, 2008, 4)
    _year_ticks(ax2, 2012, 2)
    for a in axes:
        a.set_xlim(right=_dates([data.HOLDOUT_UTC + 700 * 86400])[0])
    ax.legend(loc="upper left", frameon=False, fontsize=9, labelcolor=INK)
    fig.suptitle("The two nearest candidates rise slowly, in a few big steps", x=0.01, ha="left", fontsize=12.5, color=INK)
    fig.text(0.01, 0.005, "1 R = the amount risked on one trade. Holdout (Feb 2024 on) never opened.", fontsize=8.5, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(FIG / "equity_candidates.png", facecolor=SURFACE)
    plt.close(fig)


def fig_h4(best) -> None:
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    _style(ax)
    ax.axhline(0, color=AXIS, linewidth=0.9)
    ax.axvspan(_dates([data.VAL_UTC])[0], _dates([data.HOLDOUT_UTC])[0], color=SHADE, zorder=0)
    ax.text(_dates([data.VAL_UTC + 40 * 86400])[0], 0.97, "validation", transform=ax.get_xaxis_transform(),
            fontsize=8.5, color=INK2, va="top")
    names = {"S1": "S1 Donchian", "S2": "S2 trend pullback", "S3": "S3 Ichimoku", "S4a": "S4a Ichimoku + RF", "S4b": "S4b pullback + Ichimoku"}
    ends = []
    for st, color in zip(("S1", "S2", "S3", "S4a", "S4b"), SLOTS):
        cid = best[(st, "H4")]
        x, y = _curve(ax, trades_npz(cid), color, names[st])
        ends.append((y, f"{st} {y:+.0f}R", color, x))
    _end_labels(ax, ends, _dates([data.HOLDOUT_UTC + 60 * 86400])[0], 5.5)
    ax.set_xlim(right=_dates([data.HOLDOUT_UTC + 800 * 86400])[0])
    _year_ticks(ax, 2008, 2)
    ax.set_ylabel("cumulative net result (R)", fontsize=9.5, color=INK2)
    ax.legend(loc="upper left", frameon=False, fontsize=9, labelcolor=INK)
    ax.set_title("H4: best setup of each strategy, stressed costs, no filter", fontsize=12, color=INK, loc="left")
    fig.tight_layout()
    fig.savefig(FIG / "equity_h4.png", facecolor=SURFACE)
    plt.close(fig)


def fig_edge(m, best) -> None:
    rows = sorted(best.items(), key=lambda kv: (TF_ORDER[kv[0][1]], STRATS.index(kv[0][0])))
    labels = [f"{tf}  {st}" for (st, tf), _ in rows]
    gross = [num(m[(cid, "stressed", "dev+val")], "gross_r") for _, cid in rows]
    net = [num(m[(cid, "stressed", "dev+val")], "exp_r") for _, cid in rows]
    fig, ax = plt.subplots(figsize=(9, 7.2), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    _style(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    y = np.arange(len(rows))[::-1]
    h = 0.36
    ax.barh(y + h / 2 + 0.01, gross, height=h, color=SLOTS[0], label="before costs", edgecolor=SURFACE, linewidth=1)
    ax.barh(y - h / 2 - 0.01, net, height=h, color=SLOTS[1], label="after stressed costs", edgecolor=SURFACE, linewidth=1)
    ax.axvline(0, color=AXIS, linewidth=1)
    for yi, (key, _), v in zip(y, rows, net):
        if key[1] == "H4":                                   # selective labels: the only timeframe left near zero or above
            ax.text(max(v, 0) + 0.006, yi - h / 2 - 0.01, f"{v:+.3f}", va="center", ha="left", fontsize=8.5, color=INK)
    ax.set_yticks(y, labels, fontsize=9, color=INK)
    ax.set_xlabel("average result per trade (R), 2008 to Feb 2024", fontsize=9.5, color=INK2)
    for i in range(1, len(rows)):
        if rows[i][0][1] != rows[i - 1][0][1]:
            ax.axhline(y[i] + 0.5, color=GRID, linewidth=0.8)
    ax.legend(loc="lower left", frameon=False, fontsize=9, labelcolor=INK)
    ax.set_title("Costs erase the edge everywhere except H4", fontsize=12.5, color=INK, loc="left")
    fig.text(0.01, 0.005, "Best no-filter setup per strategy and timeframe. S5 = session-open breakout (M5, M15 only).",
             fontsize=8.5, color=INK2)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(FIG / "edge_vs_costs.png", facecolor=SURFACE)
    plt.close(fig)


# ------------------------------------------------------------------ report
def fill(text: str, name: str, body: str) -> str:
    pat = re.compile(rf"(<!-- gen:{name} -->).*?(<!-- /gen:{name} -->)", re.S)
    if not pat.search(text):
        raise KeyError(f"REPORT.md has no gen:{name} block")
    return pat.sub(lambda mm: mm.group(1) + "\n" + body + "\n" + mm.group(2), text)


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    combos, m = load()
    best = best_no_filter(combos, m)
    fig_candidates()
    fig_h4(best)
    fig_edge(m, best)
    text = REPORT.read_text(encoding="utf-8")
    for name, body in (("best_by_tf", table_best(combos, m, best)), ("candidates", table_candidates()),
                       ("risk", table_risk()), ("capital", table_capital()), ("all", table_all(combos, m))):
        text = fill(text, name, body)
    REPORT.write_text(text, encoding="utf-8")
    print("REPORT.md tables and figures rebuilt")


if __name__ == "__main__":
    main()
