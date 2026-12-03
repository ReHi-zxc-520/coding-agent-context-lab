"""Render the 15 per-task offline measurements using Matplotlib."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
runs = json.loads((HERE.parent / "experiments/multi/results.json").read_text())["runs"]
labels = [r["instance_id"].split("__")[1] for r in runs]
fig, ax = plt.subplots(figsize=(9, 6.6), layout="constrained")
for offset, name, marker, color, label in [
    (-0.18, "window", "o", "#007286", "Last 3 rounds"),
    (0.0, "compact", "+", "#933426", "Last 3 + latest failure"),
    (0.18, "dedup", "s", "#35374c", "Exact deduplication"),
]:
    ax.scatter([r["percent_saved"][name + "_bytes"] for r in runs],
               [i + offset for i in range(len(runs))], s=31,
               label=label, marker=marker, color=color)
ax.set_yticks(range(len(runs)), labels)
ax.invert_yaxis()
ax.set_xlim(-3, 100)
ax.grid(axis="x", alpha=0.2)
ax.set_axisbelow(True)
ax.set_xlabel("Reduction in cumulative visible UTF-8 bytes vs. full history (%)")
ax.set_title("Context savings on 15 recorded repair tasks", loc="left", weight="bold", pad=14)
ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.19), ncol=3, frameon=False)
ax.spines[["top", "right"]].set_visible(False)
fig.savefig(HERE / "offline-savings.png", dpi=160)
