"""Turn the collected ratings into the clean score files, summary tables and figures.

Run from the repository root:
    pip install pandas matplotlib
    python analysis/run_analysis.py

Reads
  data/raw/human/ratings_P0*.csv   files the participants downloaded from START.html (optional:
                                   if none are there, data/human_scores.csv is used as typed in)
  data/ai_scores.csv               one row per agent trial, filled in by hand from the agent's JSON
  human_study/version_labels.csv   which packet label (A/B) is the original / modified build
  human_study/play_order.csv       which version each participant played first
Writes
  data/human_scores.csv            participant_id, game, version, play_order, played_first, 3 ratings, total_30
  data/ai_scores.csv               same file with total_30 filled in
  results/summary.csv / .md        mean, SD, n per rater group x game x version x metric
  results/preference.csv / .md     which version each group preferred, per game, and whether they agree
  results/order_effect.csv         human totals split by which version was played first
  results/fig1_total_by_game.png   mean total (/30) by game and version, humans vs AI
  results/fig2_by_metric.png       the three ratings separately
"""
import glob
import os
import sys

import pandas as pd

METRICS = ["engagement", "functionality", "willingness_to_continue"]
LABELS = {"engagement": "Engagement", "functionality": "Functionality",
          "willingness_to_continue": "Willingness to continue", "total_30": "Total (/30)"}
GAMES = ["water-sort", "gem-match", "2048", "retroban"]
GAME_NAMES = {"water-sort": "Water Sort", "gem-match": "Gem Match", "2048": "2048", "retroban": "Retroban"}
VERSIONS = ["original", "modified"]

root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
P = lambda *a: os.path.join(root, *a)
os.makedirs(P("results"), exist_ok=True)
warnings = []

labels = pd.read_csv(P("human_study", "version_labels.csv"))
label_to_version = {}
for r in labels.itertuples():
    label_to_version[(r.game, r.original_label)] = "original"
    label_to_version[(r.game, r.modified_label)] = "modified"
order = pd.read_csv(P("human_study", "play_order.csv"))

# ------------------------------------------------------------------ human scores
human_template = pd.read_csv(P("data", "human_scores.csv"), dtype={"participant_id": str})
raw_files = sorted(glob.glob(P("data", "raw", "human", "*.csv")))
if raw_files:
    raw = pd.concat([pd.read_csv(f, dtype=str) for f in raw_files], ignore_index=True)
    raw = raw.drop(columns=[c for c in raw.columns if "name" in c.lower()], errors="ignore")  # never keep names
    raw = raw.rename(columns={"player_code": "participant_id", "engaging_1to10": "engagement",
                              "functionality_1to10": "functionality", "continue_1to10": "willingness_to_continue"})
    raw["version"] = [label_to_version.get((g, v)) for g, v in zip(raw.game, raw.version_label)]
    bad = raw[raw.version.isna()]
    if len(bad):
        warnings.append(f"{len(bad)} human rows have an unknown game/version label and were skipped")
        raw = raw.dropna(subset=["version"])
    h = human_template.drop(columns=METRICS + ["total_30", "comments"]).merge(
        raw[["participant_id", "game", "version"] + METRICS + ["comments"]],
        on=["participant_id", "game", "version"], how="left")
    # check the play order participants actually used matches the assignment
    raw_pos = raw.set_index(["participant_id", "game", "version"]).play_position.astype(float)
    for r in h.itertuples():
        k = (r.participant_id, r.game, r.version)
        if k in raw_pos.index and int(raw_pos[k]) != int(r.play_order):
            warnings.append(f"{r.participant_id} {r.game} {r.version}: played in position {int(raw_pos[k])}, "
                            f"assigned {r.play_order}")
else:
    h = human_template.copy()
for m in METRICS:
    h[m] = pd.to_numeric(h[m], errors="coerce")
h["total_30"] = h[METRICS].sum(axis=1, min_count=3)
h = h[["participant_id", "game", "version", "play_order", "played_first"] + METRICS + ["total_30", "comments"]]
h.to_csv(P("data", "human_scores.csv"), index=False)

# ------------------------------------------------------------------ AI scores
ai = pd.read_csv(P("data", "ai_scores.csv"), dtype=str)
for m in METRICS:
    ai[m] = pd.to_numeric(ai[m], errors="coerce")
ai["total_30"] = ai[METRICS].sum(axis=1, min_count=3)
ai.to_csv(P("data", "ai_scores.csv"), index=False)

for name, df, need in [("human", h, 6), ("AI", ai, 5)]:
    for g in GAMES:
        for v in VERSIONS:
            n = df[(df.game == g) & (df.version == v)].total_30.notna().sum()
            if n < need:
                warnings.append(f"{name}: {g} {v} has {n} complete ratings (need {need})")
    for m in METRICS:
        out = df[m].dropna()
        if ((out < 1) | (out > 10) | (out % 1 != 0)).any():
            warnings.append(f"{name}: some {m} values are not integers from 1 to 10")

# ------------------------------------------------------------------ summaries
long = pd.concat([h.assign(rater="Humans"), ai.assign(rater="AI agent")], ignore_index=True)
cols = METRICS + ["total_30"]
summ = (long.melt(id_vars=["rater", "game", "version"], value_vars=cols, var_name="metric", value_name="score")
        .dropna(subset=["score"]).groupby(["rater", "game", "version", "metric"]).score
        .agg(mean="mean", sd="std", n="count").reset_index())
summ["mean"] = summ["mean"].round(2)
summ["sd"] = summ["sd"].round(2)
summ.to_csv(P("results", "summary.csv"), index=False)


def cell(rater, g, v, m):
    s = summ[(summ.rater == rater) & (summ.game == g) & (summ.version == v) & (summ.metric == m)]
    if s.empty:
        return "–"
    r = s.iloc[0]
    return f"{r['mean']:.2f} ± {r['sd']:.2f}" if pd.notna(r["sd"]) else f"{r['mean']:.2f}"


md = ["# Summary of ratings (mean ± SD)\n",
      "Humans: n = 6 participants per cell. AI agent: n = 5 independent trials per cell.\n"]
for g in GAMES:
    md.append(f"\n## {GAME_NAMES[g]}\n")
    md.append("| Metric | Humans · original | Humans · modified | AI · original | AI · modified |")
    md.append("|---|---|---|---|---|")
    for m in cols:
        md.append(f"| {LABELS[m]} | " + " | ".join(cell(r, g, v, m) for r in ["Humans", "AI agent"] for v in VERSIONS) + " |")
open(P("results", "summary.md"), "w").write("\n".join(md) + "\n")

# preference per game
pref_rows = []
for g in GAMES:
    row = {"game": g}
    for rater, df in [("human", h), ("ai", ai)]:
        mo = df[(df.game == g) & (df.version == "original")].total_30.mean()
        mm = df[(df.game == g) & (df.version == "modified")].total_30.mean()
        row[f"{rater}_original_mean_total"] = round(mo, 2) if pd.notna(mo) else None
        row[f"{rater}_modified_mean_total"] = round(mm, 2) if pd.notna(mm) else None
        row[f"{rater}_diff_modified_minus_original"] = round(mm - mo, 2) if pd.notna(mo) and pd.notna(mm) else None
        row[f"{rater}_preferred"] = (None if pd.isna(mo) or pd.isna(mm) else
                                     "modified" if mm > mo else "original" if mo > mm else "tie")
    # per-participant paired preference
    w = h[h.game == g].pivot_table(index="participant_id", columns="version", values="total_30")
    if {"original", "modified"} <= set(w.columns):
        d = (w["modified"] - w["original"]).dropna()
        row["humans_preferring_modified"] = int((d > 0).sum())
        row["humans_preferring_original"] = int((d < 0).sum())
        row["humans_tied"] = int((d == 0).sum())
    row["same_preference"] = (row["human_preferred"] == row["ai_preferred"]) if row["human_preferred"] and row["ai_preferred"] else None
    pref_rows.append(row)
pref = pd.DataFrame(pref_rows)
pref.to_csv(P("results", "preference.csv"), index=False)
lines = ["# Which version did each group prefer? (mean total out of 30)\n",
         "| Game | Humans: original → modified | Humans prefer | Individual humans (mod / orig / tie) | AI: original → modified | AI prefers | Same? |",
         "|---|---|---|---|---|---|---|"]
for r in pref_rows:
    f = lambda x: "–" if x is None else f"{x:.2f}"
    lines.append(f"| {GAME_NAMES[r['game']]} | {f(r['human_original_mean_total'])} → {f(r['human_modified_mean_total'])} | "
                 f"{r['human_preferred'] or '–'} | {r.get('humans_preferring_modified', '–')} / "
                 f"{r.get('humans_preferring_original', '–')} / {r.get('humans_tied', '–')} | "
                 f"{f(r['ai_original_mean_total'])} → {f(r['ai_modified_mean_total'])} | {r['ai_preferred'] or '–'} | "
                 f"{'–' if r['same_preference'] is None else ('yes' if r['same_preference'] else 'no')} |")
open(P("results", "preference.md"), "w").write("\n".join(lines) + "\n")

(h.groupby(["game", "played_first", "version"]).total_30.agg(["mean", "count"]).round(2)
 .reset_index().to_csv(P("results", "order_effect.csv"), index=False))

# ------------------------------------------------------------------ figures
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError:
    plt = None
    warnings.append("matplotlib not installed: figures skipped (pip install matplotlib)")

COL = {"original": "#257de0", "modified": "#f47230"}   # categorical slots 1 and 2, used for version everywhere
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"


def bars(ax, rater, metric, ymax):
    width = 0.36
    for i, v in enumerate(VERSIONS):
        xs, ms, sds = [], [], []
        for j, g in enumerate(GAMES):
            s = summ[(summ.rater == rater) & (summ.game == g) & (summ.version == v) & (summ.metric == metric)]
            xs.append(j + (i - 0.5) * (width + 0.04))
            ms.append(s["mean"].iloc[0] if len(s) else float("nan"))
            sds.append(s["sd"].iloc[0] if len(s) and pd.notna(s["sd"].iloc[0]) else 0)
        ax.bar(xs, ms, width, color=COL[v], label=v.capitalize(), zorder=2,
               yerr=sds, error_kw=dict(ecolor=INK2, elinewidth=1, capsize=3, zorder=3))
        for x, m_, sd in zip(xs, ms, sds):
            if pd.notna(m_):
                ax.text(x, m_ + sd + ymax * 0.015, f"{m_:.1f}", ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_xticks(range(len(GAMES)), [GAME_NAMES[g] for g in GAMES], fontsize=9, color=INK)
    ax.set_ylim(0, ymax * 1.12)
    ax.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
    for sp in ["top", "right"]:
        ax.spines[sp].set_visible(False)
    for sp in ["left", "bottom"]:
        ax.spines[sp].set_color("#bdbdbd")
    ax.tick_params(colors=INK2, labelsize=8)


if plt is not None and summ.shape[0]:
    plt.rcParams.update({"font.family": "DejaVu Sans"})
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, rater, n in zip(axes, ["Humans", "AI agent"], ["n = 6 participants", "n = 5 trials"]):
        bars(ax, rater, "total_30", 30)
        ax.set_title(f"{rater} ({n} per bar)", fontsize=11, color=INK, loc="left")
    axes[0].set_ylabel("Mean total score (out of 30)", color=INK2, fontsize=9)
    axes[1].legend(frameon=False, fontsize=9, loc="upper right")
    fig.suptitle("Mean total rating by game and version", x=0.01, y=0.985, ha="left", fontsize=13, color=INK)
    fig.text(0.01, 0.005, "Error bars: ±1 SD. Raw scores: data/human_scores.csv, data/ai_scores.csv.", fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.97))
    fig.savefig(P("results", "fig1_total_by_game.png"), dpi=200)
    plt.close(fig)

    fig, axes = plt.subplots(3, 2, figsize=(10, 9), sharey=True)
    for i, m in enumerate(METRICS):
        for j, rater in enumerate(["Humans", "AI agent"]):
            bars(axes[i, j], rater, m, 10)
            axes[i, j].set_title(f"{LABELS[m]} · {rater}", fontsize=10, color=INK, loc="left")
        axes[i, 0].set_ylabel("Mean rating (1–10)", color=INK2, fontsize=9)
    axes[0, 1].legend(frameon=False, fontsize=9, loc="upper right")
    fig.suptitle("Mean rating by category, game and version", x=0.01, ha="left", fontsize=13, color=INK)
    fig.text(0.01, 0.005, "Error bars: ±1 SD. Humans n = 6, AI n = 5 trials per bar.", fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.02, 1, 0.96))
    fig.savefig(P("results", "fig2_by_metric.png"), dpi=200)
    plt.close(fig)

print(open(P("results", "preference.md")).read())
if warnings:
    print("CHECKS:")
    for w in warnings:
        print("  -", w)
else:
    print("CHECKS: all 48 human and 40 AI rows complete and valid.")
