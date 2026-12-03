"""Testes da programação dinâmica (Parte 2): knapsack 0/1 com restrições."""

import unittest

from solar_system.mission_planner import MissionPlanner
from tests.menu import build_catalog


class TestDynamicProgramming(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.catalog = build_catalog()
        cls.planner = MissionPlanner(cls.catalog)

    def test_dp_respects_budget(self):
        plan = self.planner.plan_dp(30.0, 10)
        self.assertLessEqual(plan.used_cost, 30.0)

    def test_dp_respects_max_missions(self):
        plan = self.planner.plan_dp(1000.0, 3)
        self.assertLessEqual(plan.missions_used(), 3)

    def test_dp_empty_when_budget_too_small(self):
        plan = self.planner.plan_dp(0.01, 4)
        self.assertEqual(plan.selected, [])

    def test_dp_never_worse_than_greedy(self):
        for budget in (10.0, 30.0, 80.0, 200.0):
            greedy = self.planner.plan_greedy(budget, 4)
            dp = self.planner.plan_dp(budget, 4)
            self.assertGreaterEqual(dp.total_benefit,
                                     greedy.total_benefit)
            self.assertLessEqual(dp.used_cost, budget + 1e-9)

    def test_dp_matches_brute_force_on_planets(self):
        planets = [c for c in self.planner.candidates()
                   if c.body.body_type == "Planet"]
        self.assertLessEqual(len(planets), 20)
        for budget in (5.5, 10.0, 25.0, 50.0, 100.0):
            for gran in (0.01, 0.05, 0.1):
                dp = self.planner.plan_dp(budget, 3, candidates=planets,
                                          granularity=gran)
                brute = self.planner.plan_optimal(budget, 3,
                                                   candidates=planets)
                self.assertAlmostEqual(dp.total_benefit,
                                        brute.total_benefit, places=6)

    def test_one_per_host_constraint_matches_brute_force(self):
        small = [c for c in self.planner.candidates()
                 if c.body.around_planet_id in ("terre", "mars")
                 or c.body.body_type in ("Planet", "Dwarf Planet")]
        self.assertLessEqual(len(small), 20)

        def brute(budget, max_m):
            best = 0
            n = len(small)
            for mask in range(1 << n):
                if bin(mask).count("1") > max_m:
                    continue
                used = 0.0
                benefit = 0.0
                hosts = []
                valid = True
                for i in range(n):
                    if mask & (1 << i):
                        candidate = small[i]
                        host = candidate.body.around_planet_id
                        if host and host in hosts:
                            valid = False
                            break
                        hosts.append(host)
                        used += candidate.cost
                        benefit += candidate.benefit
                if valid and used <= budget and benefit > best:
                    best = benefit
            return best

        for budget in (8.0, 15.0, 40.0):
            dp = self.planner.plan_dp(budget, 4, candidates=small,
                                      granularity=0.01, one_per_host=True)
            self.assertAlmostEqual(dp.total_benefit, brute(budget, 4),
                                    places=6)


if __name__ == "__main__":
    unittest.main()