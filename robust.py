"""Budgeted and ellipsoidal uncertainty with static or adaptive allocation."""

from itertools import combinations

import gurobipy as gp
import numpy as np
from scipy.stats import chi2

from facility import first_stage, investment_only, model, solve, transportation


def uncertainty(data, gamma, use_base=False):
    if not isinstance(gamma, int) or not 0 <= gamma <= len(data.base):
        raise ValueError("Expected an integer budget between zero and the customer count")
    nominal = data.base if use_base else data.demand.min(axis=0)
    return nominal, np.maximum(0, data.demand.max(axis=0) - nominal)


def dual(data, gamma, use_base=False):
    """Static allocation with a separate dual protection term per site."""
    nominal, deviation = uncertainty(data, gamma, use_base)
    I, J = data.customers, data.sites
    with model("dual") as m:
        w, investment = first_stage(m, data)
        x = m.addVars(I, J, name="share")
        pi = m.addVars(J, name="threshold")
        mu = m.addVars(I, J, name="excess")
        m.addConstrs(x.sum(i, "*") == 1 for i in I)
        for j in J:
            load = gp.quicksum(nominal[i] * x[i, j] for i in I)
            m.addConstr(load + gamma * pi[j] + mu.sum("*", j) <= w[j])
            for i in I:
                m.addConstr(pi[j] + mu[i, j] >= deviation[i] * x[i, j])
        m.setObjective(investment)
        return solve(m)


def cutting_plane(data, gamma, initial=0, max_steps=300):
    """Separate each site's worst load by sorting its assigned deviations."""
    nominal, deviation = uncertainty(data, gamma)
    I, J = data.customers, data.sites
    with model("cutting_planes") as m:
        w, investment = first_stage(m, data)
        x = m.addVars(I, J, name="share")
        m.addConstrs(x.sum(i, "*") == 1 for i in I)
        m.setObjective(investment)

        def add_row(j, demand):
            m.addConstr(gp.quicksum(demand[i] * x[i, j] for i in I) <= w[j])

        rng = np.random.default_rng(3056)
        for j in J:
            add_row(j, nominal)
        for _ in range(initial):
            d = nominal.copy()
            selected = rng.choice(len(I), gamma, replace=False)
            d[selected] += deviation[selected]
            for j in J:
                add_row(j, d)
        history = []
        for _ in range(max_steps):
            history.append(solve(m))
            shares, installed = m.getAttr("X", x), m.getAttr("X", w)
            violations = 0
            for j in J:
                fraction = np.array([shares[i, j] for i in I])
                selected = np.argsort(-(deviation * fraction))[:gamma]
                d = nominal.copy()
                d[selected] += deviation[selected]
                if d @ fraction > installed[j] + 1e-6:
                    add_row(j, d)
                    violations += 1
            if not violations:
                return history[-1], history
    raise RuntimeError("Cutting-plane iteration limit reached")


def ellipsoid(data, alpha):
    """Support in the all-ones direction under unrestricted split assignments."""
    if not 0 < alpha < 1:
        raise ValueError("Expected a confidence level in (0, 1)")
    radius = np.sqrt(chi2.ppf(alpha, len(data.base)))
    protection = radius * data.demand.sum(axis=1).std(ddof=1)
    return investment_only(data, data.base.sum() + protection)


def extremes(data, gamma):
    nominal, deviation = uncertainty(data, gamma)
    for idx in combinations(data.customers, gamma):
        d = nominal.copy()
        d[list(idx)] += deviation[list(idx)]
        yield d


def ccg(data, gamma, tolerance=1e-6):
    """Adaptive routing with a finite adversary for small examples."""
    nominal, _ = uncertainty(data, gamma)
    candidates = list(extremes(data, gamma))
    with model("scenario_master") as master:
        w, investment = first_stage(master, data)
        eta = master.addVar(name="worst_service")
        master.setObjective(investment + eta)
        # Complete routing and divisible flows make peak capacity sufficient.
        master.addConstr(w.sum() >= max(d.sum() for d in candidates))
        next_demand = nominal
        history = []
        for step in range(len(candidates) + 1):
            cost, _, _ = transportation(master, data, next_demand, w, step)
            master.addConstr(eta >= cost)
            lower = solve(master)
            installed = master.getAttr("X", w)
            worst = -float("inf")
            for d in candidates:
                with model("adversary_flow") as lp:
                    cost, _, _ = transportation(lp, data, d, installed, 0)
                    lp.setObjective(cost)
                    value = solve(lp)
                    if value > worst:
                        worst, next_demand = value, d
            upper = investment.getValue() + worst
            history.append((lower, upper))
            if upper - lower <= tolerance:
                return upper, history
    raise RuntimeError("Scenario generation failed to converge")


def conic(data, alpha):
    """Ellipsoidal protection with static assignments and second-order cones."""
    if not 0 < alpha < 1:
        raise ValueError("Expected a confidence level in (0, 1)")
    I, J = data.customers, data.sites
    centered = data.demand - data.demand.mean(axis=0)
    factor = centered * np.sqrt(chi2.ppf(alpha, len(I)) / (len(centered) - 1))
    with model("ellipsoidal") as m:
        w, investment = first_stage(m, data)
        x = m.addVars(I, J, name="share")
        t = m.addVars(J, name="protection")
        z = m.addVars(len(centered), J, lb=-gp.GRB.INFINITY, name="projection")
        m.addConstrs(x.sum(i, "*") == 1 for i in I)
        for j in J:
            for k, row in enumerate(factor):
                m.addConstr(z[k, j] == gp.quicksum(row[i] * x[i, j] for i in I))
            m.addQConstr(gp.quicksum(z[k, j] ** 2 for k in range(len(centered))) <= t[j] ** 2)
            m.addConstr(gp.quicksum(data.base[i] * x[i, j] for i in I) + t[j] <= w[j])
        m.setObjective(investment)
        return solve(m)
