"""Testes do Minimax (Parte 2): duelo de naves com poda alfa-beta."""

import unittest

from solar_system.fleet_combat import (Ship, apply_action,
                                        available_actions, best_action,
                                        initial_state, search, simulate)
from tests.menu import build_catalog


class TestFleetCombat(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        catalog = build_catalog()
        cls.earth = catalog.locate("terre")
        cls.mars = catalog.locate("mars")
        cls.ship_a = Ship.from_body(cls.earth)
        cls.ship_b = Ship.from_body(cls.mars)

    def test_ship_attributes_are_positive(self):
        self.assertGreater(self.ship_a.hull, 0)
        self.assertGreater(self.ship_a.attack, 0)
        self.assertGreater(self.ship_a.energy_max, 0)

    def test_initial_state_zero_shields_and_energy_half(self):
        state = initial_state(self.ship_a, self.ship_b)
        self.assertEqual(state[4], 0)
        self.assertEqual(state[5], 0)
        self.assertEqual(state[6], 0)
        self.assertLessEqual(state[2], self.ship_a.energy_max)

    def test_actions_filtered_by_energy(self):
        # com energia 0 só recarregar é viável
        state = (50, 50, 0, 5, 0, 0, 0)
        self.assertEqual(available_actions(state), ["recarregar"])

    def test_fire_deals_damage_and_consumes_shield(self):
        state = (50, 50, 10, 10, 0, 3, 0)  # B com escudo 3, vez de A
        new = apply_action(state, "disparar",
                           (self.ship_a, self.ship_b))
        # dano = atk - escudo (mínimo 1); escudo do B zerado depois
        expected = max(1, self.ship_a.attack - 3)
        self.assertEqual(new[1], 50 - expected)
        self.assertEqual(new[5], 0)

    def test_shield_action_raises_own_shield(self):
        state = (50, 50, 5, 5, 0, 0, 0)
        new = apply_action(state, "escudar",
                           (self.ship_a, self.ship_b))
        self.assertGreater(new[4], 0)

    def test_recharge_caps_at_max(self):
        state = (50, 50, self.ship_a.energy_max - 1, 5, 0, 0, 0)
        new = apply_action(state, "recarregar",
                           (self.ship_a, self.ship_b))
        self.assertLessEqual(new[2], self.ship_a.energy_max)

    def test_search_terminal_value_signs(self):
        # B já morto: valor de vitória positivo (vez de A)
        win = (50, -5, 10, 5, 0, 0, 0)
        self.assertGreater(search(win, (self.ship_a, self.ship_b),
                                  4, -1e9, 1e9), 0)
        # A já morto: valor negativo
        loss = (-5, 50, 5, 10, 0, 0, 0)
        self.assertLess(search(loss, (self.ship_a, self.ship_b),
                               4, -1e9, 1e9), 0)

    def test_best_action_is_a_valid_one(self):
        state = initial_state(self.ship_a, self.ship_b)
        action, value = best_action(state, (self.ship_a, self.ship_b), 6)
        self.assertIn(action, available_actions(state))

    def test_simulate_is_deterministic(self):
        first = simulate(self.ship_a, self.ship_b, 8)
        second = simulate(self.ship_a, self.ship_b, 8)
        self.assertEqual(first[1], second[1])
        self.assertEqual([e[:4] for e in first[0]],
                         [e[:4] for e in second[0]])

    def test_simulate_terminates_with_winner_or_draw(self):
        events, result = simulate(self.ship_a, self.ship_b, 8)
        self.assertIn(result[0], ("A", "B", "empate"))
        self.assertLessEqual(len(events), 200)

    def test_firing_finishes_low_hull_enemy(self):
        # B com 1 de casco: A dispara e vence imediatamente
        state = (50, 1, 10, 5, 0, 0, 0)
        action, value = best_action(state, (self.ship_a, self.ship_b), 4)
        self.assertEqual(action, "disparar")
        self.assertGreater(value, 900)  # valor de vitória


if __name__ == "__main__":
    unittest.main()