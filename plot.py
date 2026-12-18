"""Build the README chart from the recorded synthetic benchmark."""

import csv

import matplotlib.pyplot as plt


def plot():
    with open("results/objectives.csv") as stream:
        rows = list(csv.DictReader(stream))
    plt.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "uncertainty"})
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    fig.subplots_adjust(left=.075, right=.965, top=.72, bottom=.17, wspace=.24)
    fig.text(.04, .88, "What does protection against higher demand cost?",
             size=18, weight="bold", color="#153750")
    fig.text(.04, .795, "Six customers   /   Five candidate facilities   /   At most four open",
             size=11, color="#42586c")
    for method, ax, key, label, color, marker in [
        ("dual", axes[0], "objective", "Robust investment", "#106760", "o"),
        ("cuts_0", axes[1], "iterations", "Nominal start", "#274d97", "o"),
        ("cuts_5", axes[1], "iterations", "Five sampled scenarios", "#ae461d", "D"),
    ]:
        values = [r for r in rows if r["method"] == method]
        ax.plot([int(r["parameter"]) for r in values], [float(r[key]) for r in values],
                marker=marker, label=label, color=color, lw=2.4, markersize=6)
    for ax, title in zip(axes, ["Minimum investment cost", "Cutting-plane iterations"]):
        ax.set_title(title, loc="left", weight="bold", fontsize=12, color="#153750")
        ax.set_xlabel("Demand deviation budget Γ", labelpad=7)
        ax.set_xticks(range(7))
        ax.grid(axis="y", color="#dde6ef")
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=6)
    axes[1].set_yticks(range(0, 21, 4))
    axes[1].legend(frameon=False, ncol=2, loc="upper center", fontsize=9)
    fig.savefig("results/protection.svg", metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    plot()
