"""Shared capacity decisions and transportation recourse for synthetic instances."""

from dataclasses import dataclass

import gurobipy as gp
import numpy as np
from gurobipy import GRB


@dataclass
class Instance:
    fixed: np.ndarray
    unit: np.ndarray
    capacity: np.ndarray
    limit: int
    base: np.ndarray
    demand: np.ndarray
    service: np.ndarray

    @property
    def sites(self):
        return range(len(self.fixed))

    @property
    def customers(self):
        return range(len(self.base))


def example():
    """Six customers, five candidate sites and ten equally likely scenarios."""
    rng = np.random.default_rng(3056)
    base = np.array([8, 10, 7, 12, 9, 6])
    demand = base + rng.integers(-3, 5, size=(10, len(base)))
    service = rng.integers(1, 10, size=(len(base), 5)) / 10
    return Instance(np.array([21, 24, 14, 18, 17]), np.array([2, 1, 3, 2, 1.5]),
                    np.array([28, 18, 36, 24, 29]), 4, base, demand, service)


def model(name):
    m = gp.Model(name)
    m.Params.OutputFlag = 0
    m.Params.MIPGap = 0
    m.Params.FeasibilityTol = 1e-8
    m.Params.IntFeasTol = 1e-9
    m.Params.Threads = 2
    return m


def solve(m):
    m.optimize()
    if m.Status != GRB.OPTIMAL:
        raise RuntimeError(f"{m.ModelName} stopped with status {m.Status}")
    return m.ObjVal


def first_stage(m, data):
    sites = data.sites
    y = m.addVars(sites, vtype=GRB.BINARY, name="open")
    w = m.addVars(sites, name="capacity")
    m.addConstrs((w[j] <= data.capacity[j] * y[j] for j in sites), name="link")
    m.addConstr(y.sum() <= data.limit, name="site_limit")
    investment = gp.quicksum(data.fixed[j] * y[j] + data.unit[j] * w[j] for j in sites)
    return w, investment


def transportation(m, data, demand, w, tag):
    """Add a scenario in flow units. Closed sites have zero capacity."""
    I, J = data.customers, data.sites
    x = m.addVars(I, J, name=f"flow_{tag}")
    balance = m.addConstrs((x.sum(i, "*") == demand[i] for i in I), name=f"need_{tag}")
    capacity = m.addConstrs((x.sum("*", j) <= w[j] for j in J), name=f"load_{tag}")
    cost = gp.quicksum(data.service[i, j] * x[i, j] for i in I for j in J)
    return cost, balance, capacity


def investment_only(data, required):
    with model("capacity") as m:
        w, investment = first_stage(m, data)
        m.addConstr(w.sum() >= required)
        m.setObjective(investment)
        return solve(m)
