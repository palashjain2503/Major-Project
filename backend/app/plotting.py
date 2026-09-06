from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_sleep_score(score, output_path):
    fig, ax = plt.subplots(figsize=(6, 1.8))
    ax.barh(["Sleep score"], [score], color="#ff7a3d")
    ax.set_xlim(0, 100)
    ax.set_xlabel("Score")
    ax.set_title("Sleep score (0-100)")
    ax.text(score + 2, 0, f"{score}", va="center", fontsize=10)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def plot_stage_distribution(stage_percentages, targets, output_path):
    stages = ["Wake", "N1", "N2", "N3", "REM"]
    values = [float(stage_percentages.get(stage, 0.0)) for stage in stages]
    colors = ["#ff7a3d", "#ffb168", "#122c38", "#2d6a4f", "#5aa9e6"]

    fig, ax = plt.subplots(figsize=(6, 2.8))
    ax.bar(stages, values, color=colors)
    ax.set_ylim(0, 100)
    ax.set_ylabel("Percentage")
    ax.set_title("Stage distribution vs targets")
    ax.grid(axis="y", linestyle="--", alpha=0.3)

    for idx, stage in enumerate(stages):
        low, high = targets[stage]
        ax.plot([idx - 0.2, idx + 0.2], [low, low], color="#2f2f2f", lw=1)
        ax.plot([idx - 0.2, idx + 0.2], [high, high], color="#2f2f2f", lw=1)

    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def plot_stage_deviation(stage_percentages, targets, output_path):
    stages = ["Wake", "N1", "N2", "N3", "REM"]
    diffs = []
    colors = []
    for stage in stages:
        value = float(stage_percentages.get(stage, 0.0))
        low, high = targets[stage]
        if value < low:
            diffs.append(value - low)
            colors.append("#5aa9e6")
        elif value > high:
            diffs.append(value - high)
            colors.append("#ff7a3d")
        else:
            diffs.append(0.0)
            colors.append("#2d6a4f")

    fig, ax = plt.subplots(figsize=(6, 2.6))
    ax.bar(stages, diffs, color=colors)
    ax.axhline(0, color="#2f2f2f", lw=1)
    ax.set_ylabel("Deviation (%)")
    ax.set_title("Deviation from target ranges")
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def plot_sleep_wake_share(stage_percentages, output_path):
    wake = float(stage_percentages.get("Wake", 0.0))
    sleep = max(0.0, 100.0 - wake)
    fig, ax = plt.subplots(figsize=(4.5, 3.2))
    ax.pie(
        [sleep, wake],
        labels=["Sleep", "Wake"],
        autopct="%1.1f%%",
        startangle=90,
        colors=["#2d6a4f", "#ff7a3d"],
    )
    ax.set_title("Sleep vs Wake share")
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
