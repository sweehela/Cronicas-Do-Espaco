"""Testes do módulo de redes (Parte 2): Dijkstra, Kruskal, fluxo, análise e
ordenação topológica."""

import unittest

from solar_system.exploration_network import ActivityNetwork, \
    ExplorationNetwork
from solar_system.mission_planner import MissionPlanner
from tests.menu import build_catalog


def build_network():
    catalog = build_catalog()
    return ExplorationNetwork(catalog)


class TestNetwork(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.network = build_network()

    def test_network_has_all_bodies_with_orbit(self):
        # 554 do snapshot menos o que não tem órbita (semieixo > 0)
        self.assertGreaterEqual(self.network.size(), 550)
        self.assertGreater(self.network.edge_count(),
                           self.network.size())

    def test_self_path_has_zero_cost(self):
        index = self.network.resolve("terre")
        result = self.network.shortest_path(index, index)
        self.assertEqual(result[1], 0.0)

    def test_lune_to_terre_is_hierarchy_edge(self):
        lune = self.network.resolve("lune")
        terre = self.network.resolve("terre")
        result = self.network.shortest_path(lune, terre)
        path, cost = result
        self.assertEqual([b.id for b in path], ["lune", "terre"])
        # custo = 2 x |dist_lua - dist_terra| (Lua próxima da Terra)
        self.assertAlmostEqual(cost, 0.005, places=2)

    def test_unreachable_when_avoiding_sole_bridge(self):
        lune = self.network.resolve("lune")
        mars = self.network.resolve("mars")
        terre = self.network.resolve("terre")
        # a Lua só se liga à Terra; evitando a Terra, fica isolada
        result = self.network.shortest_path(lune, mars,
                                            avoid=[terre])
        self.assertIsNone(result)

    def test_mst_on_planets_connects_all(self):
        planets = [self.network.resolve(b.id)
                   for b in build_catalog().list_planets()]
        planets.append(self.network.resolve("soleil"))
        edges, total, nodes = self.network.minimum_spanning_tree(planets)
        # árvore de n vértices tem n-1 arestas
        self.assertEqual(len(edges), len(nodes) - 1)

    def test_max_flow_matches_bottleneck_single_edge(self):
        lune = self.network.resolve("lune")
        terre = self.network.resolve("terre")
        value, _used = self.network.max_flow(lune, terre)
        # a Lua liga só à Terra: o fluxo é a capacidade dessa ligação
        self.assertGreaterEqual(value, 1)

    def test_max_flow_self_is_zero(self):
        index = self.network.resolve("terre")
        value, _used = self.network.max_flow(index, index)
        self.assertEqual(value, 0)

    def test_analysis_reports_components_and_cycles(self):
        report = self.network.analysis()  # lista de pares (nome, valor)

        def value_of(target):
            for name, value in report:
                if name == target:
                    return value
            raise AssertionError(target)

        self.assertEqual(value_of("componentes conexos"), 1)
        self.assertEqual(value_of("ciclos independentes"), 7)
        ids = [b.id for b in value_of("pontos de articulação")]
        self.assertIn("soleil", ids)


class TestActivityNetwork(unittest.TestCase):

    def test_valid_topological_order(self):
        from dataclasses import dataclass

        @dataclass
        class FakeCandidate:
            body: object

        @dataclass
        class FakeBody:
            id: str
            english_name: str
            name: str = ""

        class FakePlan:
            selected = [
                FakeCandidate(FakeBody("terre", "Earth")),
                FakeCandidate(FakeBody("mars", "Mars")),
            ]

        plan = FakePlan()
        activities, dependencies = ActivityNetwork.build_from_plan(plan)
        order, blocked = ActivityNetwork.topological_order(
            activities, dependencies)
        self.assertIsNone(blocked)
        ids = [aid for aid, _label in order]
        # montar_frota vem antes de tudo; relatorio_final por último
        self.assertEqual(ids[0], "montar_frota")
        self.assertEqual(ids[-1], "relatorio_final")
        # dentro de cada corpo: mapear antes de pousar antes de amostras
        for body_id in ("terre", "mars"):
            self.assertLess(ids.index("mapear_" + body_id),
                            ids.index("pousar_" + body_id))
            self.assertLess(ids.index("pousar_" + body_id),
                            ids.index("amostras_" + body_id))

    def test_cycle_is_detected(self):
        activities = [("a", "A"), ("b", "B"), ("c", "C")]
        dependencies = [("a", "b"), ("b", "c"), ("c", "a")]
        order, blocked = ActivityNetwork.topological_order(
            activities, dependencies)
        self.assertIsNone(order)
        self.assertSetEqual(set(blocked), {"a", "b", "c"})

    def test_unknown_dependency_raises(self):
        activities = [("a", "A")]
        dependencies = [("a", "x")]
        with self.assertRaises(ValueError):
            ActivityNetwork.topological_order(activities, dependencies)


if __name__ == "__main__":
    unittest.main()