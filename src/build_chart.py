"""Generate the blog header chart: hit rate + p50 latency for all 3 retrievers.

Run as:    uv run python -m src.build_chart
Writes:    blog/comparison_chart.png
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib as mpl


ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = ROOT / "eval"
OUT = ROOT / "blog" / "comparison_chart.png"


def load(name: str) -> dict:
    return json.loads((EVAL_DIR / f"results_{name}.json").read_text())


def main() -> None:
    names_pretty = ["Basic Vector", "Graph-Enhanced", "AQL Templates"]
    names_files = ["basic", "graph", "template"]

    results = [load(n) for n in names_files]
    hit_rates = [r["summary"]["hit_rate"] * 100 for r in results]
    n_hits = [r["summary"]["n_hits"] for r in results]
    n_total = [r["summary"]["n_questions"] for r in results]
    p50 = [r["summary"]["latency_p50_ms"] for r in results]

    colors = ["#3b82f6", "#10b981", "#f59e0b"]  # blue, green, amber

    mpl.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titleweight": "bold",
    })

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    # --- Left: Hit rate ---
    ax = axes[0]
    bars = ax.bar(names_pretty, hit_rates, color=colors, edgecolor="white", linewidth=2)
    ax.set_ylim(0, 110)
    ax.set_ylabel("Hit rate @ k=5 (%)")
    ax.set_title("Retrieval accuracy", fontsize=13, pad=15)
    ax.grid(axis="y", alpha=0.3)
    for bar, hits, total in zip(bars, n_hits, n_total):
        ax.annotate(
            f"{hits}/{total}",
            xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
            xytext=(0, 6), textcoords="offset points",
            ha="center", fontsize=12, fontweight="bold",
        )

    # --- Right: Latency (log scale) ---
    ax = axes[1]
    bars = ax.bar(names_pretty, p50, color=colors, edgecolor="white", linewidth=2)
    ax.set_yscale("log")
    ax.set_ylabel("p50 latency (ms, log scale)")
    ax.set_title("Query latency", fontsize=13, pad=15)
    ax.grid(axis="y", which="both", alpha=0.3)
    for bar, val in zip(bars, p50):
        ax.annotate(
            f"{val:.1f} ms",
            xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
            xytext=(0, 4), textcoords="offset points",
            ha="center", fontsize=12, fontweight="bold",
        )

    fig.suptitle(
        "GraphRAG on ArangoDB — 3 retrievers, 10 questions",
        fontsize=15, fontweight="bold", y=1.02,
    )
    fig.tight_layout()
    fig.savefig(OUT, dpi=160, bbox_inches="tight", facecolor="white")
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
