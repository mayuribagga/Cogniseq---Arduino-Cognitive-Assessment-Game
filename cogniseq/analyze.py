"""Analyse Cogniseq sessions and write a figure plus a markdown report.

Usage:
    python -m cogniseq.analyze                          # data/sessions.csv
    python -m cogniseq.analyze --participant P01 --out reports/P01
    python -m cogniseq.analyze --sessions data/sample/pilot_sessions_2025-11-23.csv

Delirium is defined by an *acute change from the person's own baseline* and a
*fluctuating course*, so the analysis compares each condition (e.g. "POD1-am")
against the participant's own baseline rather than against a population norm,
and breaks performance down by time of day.

The thresholds used for flags are exploratory and NOT clinically validated.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

# Palette (validated categorical slots + neutral inks)
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
SERIES = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA]
INK, INK2, GRID, BAND = "#191919", "#666666", "#e6e6e6", "#efefef"
CRITICAL = "#dc3c3d"

Z_FLAG = 2.0  # |change from baseline| in baseline SDs that gets flagged


# ------------------------------------------------------------------ loading --
def load_sessions(path: Path) -> tuple[pd.DataFrame, bool]:
    """Load sessions.csv. Also accepts the v1 logger format ('Score',
    'Timestamp', ...) and converts it. Returns (df, is_legacy)."""
    df = pd.read_csv(path)
    legacy = "Score" in df.columns and "score" not in df.columns
    if legacy:
        df = pd.DataFrame({
            "session_id": [f"legacy-{i + 1}" for i in range(len(df))],
            "participant": "pilot",
            "condition": "",
            "started_at": pd.to_datetime(df["Timestamp"])
                          - pd.to_timedelta(df["Session_Length_Seconds"], unit="s"),
            "score": df["Score"],
            "duration_s": df["Session_Length_Seconds"],
            # v1 'reaction times' were timed on the PC from the start of each
            # level, so they include sequence playback and earlier presses.
            # They are not comparable with v2 latencies and are dropped.
            "median_latency_ms": np.nan,
            "cv_latency": np.nan,
            "wrong_presses": np.nan,
            "timeouts": np.nan,
        })
    df["started_at"] = pd.to_datetime(df["started_at"])
    df["hour"] = df["started_at"].dt.hour
    df["condition"] = df["condition"].fillna("").astype(str)
    return df.sort_values("started_at").reset_index(drop=True), legacy


def split_baseline(df: pd.DataFrame, baseline_n: int) -> pd.Series:
    """Boolean mask of baseline sessions: those labelled 'baseline', else the
    first `baseline_n` sessions."""
    labelled = df["condition"].str.lower().eq("baseline")
    if labelled.any():
        return labelled
    mask = pd.Series(False, index=df.index)
    mask.iloc[:baseline_n] = True
    return mask


# ---------------------------------------------------------------- metrics --
METRICS = [
    # column, label, direction in which a change is *worse*
    ("score", "Span (levels)", -1),
    ("median_latency_ms", "Median latency (ms)", +1),
    ("cv_latency", "Latency variability (CV)", +1),
]


def condition_table(df: pd.DataFrame, base: pd.Series) -> pd.DataFrame:
    groups = df.assign(block=np.where(base, "baseline",
                                      df["condition"].replace("", "unlabelled")))
    agg = groups.groupby("block", sort=False).agg(
        sessions=("score", "size"),
        span_mean=("score", "mean"),
        span_max=("score", "max"),
        median_latency_ms=("median_latency_ms", "median"),
        cv_latency=("cv_latency", "median"),
        wrong=("wrong_presses", lambda s: s.sum(min_count=1)),
        timeouts=("timeouts", lambda s: s.sum(min_count=1)),
    )
    return agg


def change_from_baseline(df: pd.DataFrame, base: pd.Series) -> pd.DataFrame:
    """z-score of each non-baseline block's mean against the baseline
    session-to-session distribution."""
    rows = []
    b = df[base]
    rest = df[~base].assign(block=df.loc[~base, "condition"].replace("", "unlabelled"))
    for block, g in rest.groupby("block", sort=False):
        for col, label, worse in METRICS:
            bv, gv = b[col].dropna(), g[col].dropna()
            if len(bv) < 3 or gv.empty:
                continue
            sd = bv.std(ddof=1)
            z = (gv.mean() - bv.mean()) / sd if sd > 0 else np.nan
            rows.append({
                "block": block, "metric": label,
                "baseline": bv.mean(), "value": gv.mean(), "z": z,
                "flag": bool(np.isfinite(z) and z * worse >= Z_FLAG),
            })
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ figure --
def _style(ax, title):
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=8)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bbbbbb")
    ax.tick_params(colors=INK2, labelsize=9)
    ax.xaxis.label.set_color(INK2)
    ax.yaxis.label.set_color(INK2)


def _unavailable(ax, title, why):
    _style(ax, title)
    ax.set_xticks([]); ax.set_yticks([])
    ax.text(0.5, 0.5, why, ha="center", va="center", color=INK2, fontsize=9,
            transform=ax.transAxes)


def _timeline(ax, df, base, col, title, ylabel, colors):
    if df[col].notna().sum() == 0:
        _unavailable(ax, title, "Not recorded in this dataset")
        return
    bv = df.loc[base, col].dropna()
    x = np.arange(1, len(df) + 1)
    if len(bv) >= 3:
        m, sd = bv.mean(), bv.std(ddof=1)
        ax.axhspan(m - Z_FLAG * sd, m + Z_FLAG * sd, color=BAND, zorder=0,
                   label=f"Baseline ±{Z_FLAG:g} SD")
        ax.axhline(m, color="#999999", linewidth=1, linestyle="--", zorder=1)
    for block, color in colors.items():
        sel = df["_block"] == block
        ax.scatter(x[sel], df.loc[sel, col], s=36, color=color, label=block,
                   edgecolor="white", linewidth=1.2, zorder=3)
    ax.plot(x, df[col].rolling(5, min_periods=3).median(), color=INK2,
            linewidth=1.5, zorder=2, label="5-session rolling median")
    ax.set_xlabel("Session")
    ax.set_ylabel(ylabel)
    _style(ax, title)


def plot(df: pd.DataFrame, base: pd.Series, title: str, out: Path) -> None:
    df = df.copy()
    df["_block"] = np.where(base, "baseline", df["condition"].replace("", "unlabelled"))
    if df["condition"].eq("").all():
        df["_block"] = np.where(base, "baseline", "sessions")
    blocks = list(dict.fromkeys(df["_block"]))
    colors = {b: SERIES[i % len(SERIES)] for i, b in enumerate(blocks)}

    has_latency = df["median_latency_ms"].notna().any()
    rows = 2 if has_latency else 1
    fig, axes = plt.subplots(rows, 2, figsize=(12, 4.3 * rows + 0.6),
                             layout="constrained", squeeze=False)
    fig.patch.set_facecolor("white")
    fig.suptitle(title, x=0.01, ha="left", fontsize=14, color=INK, fontweight="bold")

    _timeline(axes[0, 0], df, base, "score", "Memory span per session",
              "Longest sequence recalled", colors)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=len(labels),
               frameon=False, fontsize=9, labelcolor=INK2)

    # Span by hour of day: delirium fluctuates across the day.
    ax = axes[0, 1]
    hours = sorted(df["hour"].unique())
    data = [df.loc[df["hour"] == h, "score"].values for h in hours]
    ax.boxplot(data, positions=range(len(hours)), widths=0.5, showfliers=False,
               medianprops=dict(color=BLUE, linewidth=2),
               boxprops=dict(color="#999999"), whiskerprops=dict(color="#999999"),
               capprops=dict(color="#999999"))
    rng = np.random.default_rng(0)
    for i, d in enumerate(data):
        ax.scatter(i + rng.uniform(-0.12, 0.12, len(d)), d, s=16, color=BLUE,
                   alpha=0.55, edgecolor="none", zorder=3)
    ax.set_xticks(range(len(hours)), [f"{h:02d}:00" for h in hours])
    ax.set_xlabel("Hour of day")
    ax.set_ylabel("Longest sequence recalled")
    _style(ax, f"Span by time of day  (n per hour: {', '.join(str(len(d)) for d in data)})")

    if has_latency:
        _timeline(axes[1, 0], df, base, "median_latency_ms", "Response latency",
                  "Median latency per session (ms)", colors)
        _timeline(axes[1, 1], df, base, "cv_latency", "Response variability",
                  "Coefficient of variation of latency", colors)

    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)


# ------------------------------------------------------------------ report --
def _fmt(x, nd=1):
    return "–" if pd.isna(x) else f"{x:.{nd}f}"


def write_report(df, base, legacy, src, fig_path, out: Path) -> str:
    t = condition_table(df, base)
    ch = change_from_baseline(df, base)
    zero = int((df["score"] == 0).sum())
    lines = [
        "# Cogniseq session report",
        "",
        f"- Source: `{src}`  ",
        f"- Participant(s): {', '.join(sorted(df['participant'].astype(str).unique()))}  ",
        f"- Sessions: {len(df)} ({df['started_at'].min():%Y-%m-%d %H:%M} → "
        f"{df['started_at'].max():%Y-%m-%d %H:%M})  ",
        f"- Baseline: {int(base.sum())} sessions"
        + ("" if df['condition'].str.lower().eq('baseline').any()
           else " (first sessions; no session was labelled `baseline`)"),
        f"- Sessions scoring 0 (no level completed, often a false start): {zero}",
        "",
    ]
    if legacy:
        lines += ["> **Legacy (v1) data.** Latency fields were timed on the PC from the "
                  "start of each level, so they are excluded. Record with firmware v2 "
                  "for valid on-device latencies.", ""]
    lines += ["## By block", "",
              "| Block | Sessions | Mean span | Best span | Median latency (ms) | Latency CV | Wrong | Timeouts |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for block, r in t.iterrows():
        lines.append(f"| {block} | {int(r.sessions)} | {_fmt(r.span_mean)} | {int(r.span_max)} | "
                     f"{_fmt(r.median_latency_ms, 0)} | {_fmt(r.cv_latency, 2)} | "
                     f"{_fmt(r.wrong, 0)} | {_fmt(r.timeouts, 0)} |")
    lines += ["", "## Change from baseline", ""]
    if ch.empty:
        lines.append("Not enough labelled data to compare against baseline "
                     "(need ≥3 baseline sessions and at least one other block).")
    else:
        lines += ["| Block | Metric | Baseline | Value | z | |", "|---|---|---:|---:|---:|---|"]
        for _, r in ch.iterrows():
            flag = "⚠ worse than baseline" if r.flag else ""
            lines.append(f"| {r.block} | {r.metric} | {_fmt(r.baseline, 2)} | "
                         f"{_fmt(r.value, 2)} | {_fmt(r.z, 2)} | {flag} |")
    lines += ["", f"![figure]({fig_path.name})", "",
              "_Exploratory research output. Not a diagnostic test; flags use an "
              f"unvalidated |z| ≥ {Z_FLAG:g} rule. Delirium is diagnosed clinically "
              "(e.g. CAM, 4AT, DSM-5)._", ""]
    text = "\n".join(lines)
    out.write_text(text)
    return text


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sessions", type=Path, default=Path("data/sessions.csv"))
    ap.add_argument("--participant", help="analyse one participant only")
    ap.add_argument("--baseline-n", type=int, default=5,
                    help="if no session is labelled 'baseline', use the first N")
    ap.add_argument("--out", type=Path, default=Path("reports"))
    ap.add_argument("--title", default=None)
    args = ap.parse_args(argv)

    df, legacy = load_sessions(args.sessions)
    if args.participant:
        df = df[df["participant"].astype(str) == args.participant].reset_index(drop=True)
    if df.empty:
        raise SystemExit("No sessions to analyse.")
    base = split_baseline(df, args.baseline_n)

    args.out.mkdir(parents=True, exist_ok=True)
    fig_path = args.out / "cogniseq_summary.png"
    title = args.title or f"Cogniseq — {args.participant or 'all participants'}"
    plot(df, base, title, fig_path)
    text = write_report(df, base, legacy, args.sessions, fig_path, args.out / "report.md")
    print(text)
    print(f"Saved {fig_path} and {args.out / 'report.md'}")


if __name__ == "__main__":
    main()
