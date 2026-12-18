"""Expected-cost planning, single-cut and multi-cut Benders, and chance constraints."""

from contextlib import ExitStack

import gurobipy as gp
from gurobipy import GRB

from facility import first_stage, model, solve, transportation


def extensive(data):
    with model("extensive") as m:
        w, investment = first_stage(m, data)
        costs = [transportation(m, data, d, w, k)[0] for k, d in enumerate(data.demand)]
        m.setObjective(investment + gp.quicksum(costs) / len(costs))
        return solve(m)


def benders(data, multi=False, tolerance=1e-6, max_steps=200):
    """Return the best feasible objective and the bound history."""
    peak = data.demand.sum(axis=1).max()
    n = len(data.demand)
    with ExitStack() as stack:
        master = stack.enter_context(model("master"))
        w, investment = first_stage(master, data)
        master.addConstr(w.sum() >= peak)
        theta = master.addVars(n if multi else 1, name="recourse")
        master.setObjective(investment + theta.sum() / len(theta))
        problems = []
        for k, d in enumerate(data.demand):
            lp = stack.enter_context(model(f"scenario_{k}"))
            cost, balance, capacity = transportation(lp, data, d, [0] * len(w), k)
            lp.setObjective(cost)
            problems.append((lp, balance, capacity))

        upper, history = float("inf"), []
        for _ in range(max_steps):
            solve(master)
            lower = master.ObjBound
            values = master.getAttr("X", w)
            estimates = master.getAttr("X", theta)
            costs, cuts = [], []
            for lp, balance, capacity in problems:
                for j in data.sites:
                    capacity[j].RHS = values[j]
                costs.append(solve(lp))
                intercept = sum(row.Pi * row.RHS for row in balance.values())
                cuts.append(intercept + gp.quicksum(capacity[j].Pi * w[j] for j in w))

            upper = min(upper, investment.getValue() + sum(costs) / n)
            history.append((lower, upper))
            if lower > upper + 1e-6:
                raise ArithmeticError("Inconsistent Benders bounds")
            if upper - lower <= tolerance:
                return upper, history
            if multi:
                for k, cut in enumerate(cuts):
                    if costs[k] > estimates[k] + tolerance / 2:
                        master.addConstr(theta[k] >= cut)
            else:
                master.addConstr(theta[0] >= gp.quicksum(cuts) / n)
    raise RuntimeError("Benders iteration limit reached")


def chance(data, alpha):
    """Cover entire scenarios with probability at least alpha."""
    if not 0 < alpha <= 1:
        raise ValueError("Reliability must be in (0, 1]")
    totals = data.demand.sum(axis=1)
    with model("chance") as m:
        w, investment = first_stage(m, data)
        skip = m.addVars(len(totals), vtype=GRB.BINARY, name="skip")
        for k, total in enumerate(totals):
            m.addConstr(w.sum() >= total * (1 - skip[k]))
        m.addConstr(skip.sum() <= (1 - alpha) * len(totals))
        m.setObjective(investment)
        return solve(m)
