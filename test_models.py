import math
import unittest

import numpy as np
from scipy.stats import chi2

from facility import example, first_stage, investment_only, model, solve, transportation
from robust import ccg, conic, cutting_plane, dual, ellipsoid, extremes
from stochastic import benders, chance, extensive


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.data = example()

    def test_benders_bounds(self):
        optimum = extensive(self.data)
        self.assertAlmostEqual(optimum, 175.42, places=5)
        for multi in [False, True]:
            result, history = benders(self.data, multi)
            self.assertAlmostEqual(result, optimum, places=5)
            for lower, upper in history:
                self.assertLessEqual(lower, optimum + 1e-5)
                self.assertGreaterEqual(upper, optimum - 1e-5)

    def test_chance_against_order_statistic(self):
        totals = sorted(self.data.demand.sum(axis=1))
        for alpha in (0.8, 0.9, 0.95, 1.0):
            target = totals[math.ceil(len(totals) * alpha) - 1]
            self.assertAlmostEqual(chance(self.data, alpha),
                                   investment_only(self.data, target), places=5)

    def test_static_protection(self):
        for gamma in range(7):
            expected = investment_only(self.data, max(d.sum() for d in extremes(self.data, gamma)))
            self.assertAlmostEqual(dual(self.data, gamma), expected, places=5)
            for initial in (0, 5):
                result, history = cutting_plane(self.data, gamma, initial)
                self.assertAlmostEqual(result, expected, places=5)
                self.assertTrue(all(a <= b + 1e-5 for a, b in zip(history, history[1:])))

    def test_base_budget(self):
        delta = np.maximum(self.data.demand.max(axis=0) - self.data.base, 0)
        target = self.data.base.sum() + sum(sorted(delta, reverse=True)[:3])
        self.assertAlmostEqual(dual(self.data, 3, True), investment_only(self.data, target))

    def test_ellipsoid_against_covariance(self):
        sigma = np.cov(self.data.demand, rowvar=False)
        target = self.data.base.sum() + np.sqrt(chi2.ppf(.9, 6) * sigma.sum())
        for alpha in (0.8, 0.9, 0.95):
            self.assertAlmostEqual(conic(self.data, alpha), ellipsoid(self.data, alpha), delta=1e-4)
        self.assertAlmostEqual(ellipsoid(self.data, .9), investment_only(self.data, target))

    def test_ccg_against_all_scenarios(self):
        for gamma in range(7):
            with model("full_robust") as m:
                w, cost = first_stage(m, self.data)
                worst = m.addVar()
                m.setObjective(cost + worst)
                for k, d in enumerate(extremes(self.data, gamma)):
                    service, _, _ = transportation(m, self.data, d, w, k)
                    m.addConstr(worst >= service)
                optimum = solve(m)
            value, history = ccg(self.data, gamma)
            self.assertAlmostEqual(value, optimum, places=5)
            for lower, upper in history:
                self.assertLessEqual(lower, optimum + 1e-5)
                self.assertGreaterEqual(upper, optimum - 1e-5)
