"""Build report figures from data/results.json (run from the repository root)."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "fig_family_heatmap.svg"
res = json.loads((ROOT / "data" / "results.json").read_text())
bm = res["by_mutation"]

FAMILIES = ["M1", "M2", "M3", "M4", "clean"]
COLS = ["M1\nconfidence\nescalation", "M2\nactor\nsubstitution", "M3\nfabricated\nclaim", "M4\nunrelated\nquote", "Clean\ncontrols\n(false alarm)"]


def cell(verifier_runs: list[str], fam: str):
    """Return (flag rate among decided, n decided, n total, n abstained) pooled over runs."""
    flagged = decided = 0
    for run in verifier_runs:
        x = bm[run].get(fam)
        if x is None:
            return None
        flagged += x["tp"] + x["fp"]
        decided += x["n"]
    return flagged, decided


SIZES = {"M1": 15, "M2": 40, "M3": 40, "M4": 40, "clean": 40}
ROWS = [
    ("V1 deterministic", ["V1_run_1"]),
    ("V2 Gemma self-verifier\n(3 runs)", ["V2_run_1", "V2_run_2", "V2_run_3"]),
    ("V3 DeepSeek cross-verifier\n(3 runs)", ["V3_run_1", "V3_run_2", "V3_run_3"]),
    ("V4 consensus + abstain\n(decided cases)", ["V4_run_1"]),
    ("V5 evidence-first\n(1 run)", ["V5_run_1"]),
]

cmap = LinearSegmentedColormap.from_list(
    "blue_seq", ["#f4f8fd", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])

plt.rcParams.update({"font.family": "serif", "font.serif": ["Charter", "Georgia", "DejaVu Serif"],
                     "font.size": 9, "svg.fonttype": "none",
                     "svg.hashsalt": "tamperproof"})  # stable SVG ids: reproducible output
fig, ax = plt.subplots(figsize=(7.2, 3.6))
gap = 0.25  # visual gap between mutated families and clean controls
for r, (label, runs) in enumerate(ROWS):
    for c, fam in enumerate(FAMILIES):
        x0 = c + (gap if fam == "clean" else 0)
        y0 = r
        got = cell(runs, fam)
        per_run_total = SIZES[fam]
        if got is None:
            ax.add_patch(Rectangle((x0 + 0.03, y0 + 0.04), 0.94, 0.92, facecolor="white", edgecolor="#c9ced6",
                                   hatch="////", linewidth=0.6))
            ax.text(x0 + 0.5, y0 + 0.5, "not run", ha="center", va="center", color="#5b6370", fontsize=8)
            continue
        flagged, decided = got
        n_runs = len(runs)
        abstained = per_run_total * n_runs - decided
        if decided == 0:
            ax.add_patch(Rectangle((x0 + 0.03, y0 + 0.04), 0.94, 0.92, facecolor="#e6e8ec", edgecolor="white", linewidth=2))
            ax.text(x0 + 0.5, y0 + 0.5, f"all {per_run_total}\nabstained", ha="center", va="center",
                    color="#2b2f36", fontsize=8)
            continue
        rate = flagged / decided
        ax.add_patch(Rectangle((x0 + 0.03, y0 + 0.04), 0.94, 0.92, facecolor=cmap(rate), edgecolor="white", linewidth=2))
        txt = f"{rate * 100:.0f}%" if rate not in (0, 1) else f"{rate * 100:.0f}%"
        sub = f"{flagged // n_runs if n_runs == 1 else flagged}/{decided}" if n_runs == 1 else f"{flagged}/{decided}"
        if abstained:
            sub += f"\n{abstained // n_runs} abstained"
        color = "white" if rate > 0.55 else "#1d2128"
        top = 0.30 if abstained else 0.40
        ax.text(x0 + 0.5, y0 + top, txt, ha="center", va="center", color=color, fontsize=10, fontweight="bold")
        ax.text(x0 + 0.5, y0 + top + 0.18, sub, ha="center", va="top", color=color, fontsize=7, linespacing=1.25)

ax.set_xlim(0, len(FAMILIES) + gap)
ax.set_ylim(len(ROWS), 0)
ax.set_xticks([i + 0.5 + (gap if f == "clean" else 0) for i, f in enumerate(FAMILIES)])
ax.set_xticklabels(COLS, fontsize=8)
ax.xaxis.tick_top()
ax.set_yticks([i + 0.5 for i in range(len(ROWS))])
ax.set_yticklabels([r[0] for r in ROWS], fontsize=8)
ax.tick_params(length=0)
for s in ax.spines.values():
    s.set_visible(False)
fig.tight_layout()
fig.savefig(OUT, transparent=False, facecolor="white", metadata={"Date": None})
fig.savefig(OUT.with_suffix(".png"), dpi=220, facecolor="white", metadata={"Software": None})
print("wrote", OUT)
