"""Run the synthetic comparison and save objectives and iteration histories."""

import csv
from pathlib import Path

from facility import example
from robust import ccg, conic, cutting_plane, dual, ellipsoid
from stochastic import benders, chance, extensive


def run():
    data = example()
    rows, bounds = [], []

    def add(name, parameter, objective, history=()):
        rows.append([name, parameter, round(objective, 6), len(history) or ""])
        for step, entry in enumerate(history, 1):
            lower, upper = entry if isinstance(entry, tuple) else (entry, None)
            bounds.append([name, parameter, step, round(lower, 6),
                           "" if upper is None else round(upper, 6)])

    add("extensive", "", extensive(data))
    for multi in [False, True]:
        add("multi" if multi else "single", "", *benders(data, multi))
    for alpha in [0.8, 0.9, 0.95]:
        add("chance", alpha, chance(data, alpha))
        add("ellipsoid", alpha, ellipsoid(data, alpha))
        add("conic", alpha, conic(data, alpha))
    for gamma in range(len(data.base) + 1):
        add("base_budget", gamma, dual(data, gamma, use_base=True))
        add("dual", gamma, dual(data, gamma))
        for count in [0, 5]:
            add(f"cuts_{count}", gamma, *cutting_plane(data, gamma, count))
        add("ccg", gamma, *ccg(data, gamma))
    return rows, bounds


if __name__ == "__main__":
    results, trace = run()
    Path("results").mkdir(exist_ok=True)
    for name, header, rows in [
        ("objectives", "method parameter objective iterations", results),
        ("bounds", "method parameter iteration lower upper", trace),
    ]:
        with Path(f"results/{name}.csv").open("w", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(header.split())
            writer.writerows(rows)
    print(f"Wrote {len(results)} objectives and {len(trace)} iterations to results/")
