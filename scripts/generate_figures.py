"""Render publication figures from measured SentinelAI artifacts."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import pandas as pd

ARTIFACTS = Path("artifacts")
OUTPUT = Path("docs/submission/figures")
COLORS = ["#28608C", "#087F70", "#A0502F"]


def style(axis, xlabel, ylabel, title):
    axis.set(xlabel=xlabel, ylabel=ylabel, title=title)
    axis.spines[["top", "right"]].set_visible(False)
    axis.grid(alpha=0.18)
    axis.legend(frameon=False, fontsize=8)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "axes.titleweight": "bold"})
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 3.4), layout="constrained")
    pr = pd.read_csv(ARTIFACTS / "precision_recall.csv")
    for color, (grade, data) in zip(COLORS, pr.groupby("grade")):
        axes[0].plot(data.recall, data.precision, color=color, label=grade)
    style(axes[0], "Recall", "Precision", "Temporal holdout precision–recall")
    axes[0].xaxis.set_major_formatter(PercentFormatter(1))
    axes[0].yaxis.set_major_formatter(PercentFormatter(1))
    reliability = pd.read_csv(ARTIFACTS / "reliability.csv")
    for color, (name, data) in zip(COLORS, reliability.groupby("model")):
        axes[1].plot(data.mean_predicted, data.observed_frequency, "-o", color=color,
                     label=name, markersize=3)
    axes[1].plot([0, 1], [0, 1], "--", color="#738297", label="Perfect calibration")
    style(axes[1], "Mean predicted probability", "Observed positive fraction",
          "True Positive reliability")
    axes[1].xaxis.set_major_formatter(PercentFormatter(1))
    axes[1].yaxis.set_major_formatter(PercentFormatter(1))
    fig.savefig(OUTPUT / "probability_evaluation.png", dpi=210)
    plt.close(fig)

    rounds = json.loads((ARTIFACTS / "active_learning.json").read_text())["rounds"]
    mean = pd.DataFrame(rounds).groupby(["labels", "strategy"], as_index=False)[
        ["macro_f1", "tp_recall"]
    ].mean()
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 3.4), layout="constrained")
    for axis, metric, title in zip(axes, ("macro_f1", "tp_recall"),
                                   ("Macro F1", "True Positive recall")):
        for color, (strategy, data) in zip(COLORS, mean.groupby("strategy")):
            axis.plot(data.labels, data[metric], "-o", color=color,
                      label=strategy.capitalize(), markersize=4)
        style(axis, "Acquired development labels", title, title)
        axis.set_xticks(sorted(mean.labels.unique()))
    fig.savefig(OUTPUT / "active_learning_curves.png", dpi=210)
    plt.close(fig)


if __name__ == "__main__":
    main()
