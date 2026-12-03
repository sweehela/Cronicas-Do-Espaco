"""Testes da Árvore B (Parte 2): inserção, busca por faixa, duplicatas e métricas."""

import unittest

from solar_system.structures.btree import BTree


class TestBTree(unittest.TestCase):

    def setUp(self):
        self.tree = BTree(min_degree=3)

    def test_insert_and_search(self):
        self.tree.insert(10, "a")
        self.tree.insert(20, "b")
        self.tree.insert(30, "c")
        self.assertEqual(self.tree.search(20), ["b"])
        with self.assertRaises(KeyError):
            self.tree.search(99)

    def test_duplicate_keys_accumulate(self):
        self.tree.insert(5, "x")
        self.tree.insert(5, "y")
        self.tree.insert(5, "z")
        self.assertEqual(self.tree.search(5), ["x", "y", "z"])
        self.assertEqual(len(self.tree), 1)  # uma chave

    def test_range_query_inclusive_and_sorted(self):
        for key in (5, 1, 9, 3, 7, 2, 8, 4, 6):
            self.tree.insert(key, key)
        result = [key for key, _values in self.tree.range_query(3, 7)]
        self.assertEqual(result, [3, 4, 5, 6, 7])

    def test_range_query_empty(self):
        for key in (1, 2, 3):
            self.tree.insert(key, key)
        self.assertEqual(self.tree.range_query(10, 20), [])

    def test_minimum_and_maximum(self):
        for key in (7, 1, 9, 3):
            self.tree.insert(key, key)
        self.assertEqual(self.tree.minimum()[0], 1)
        self.assertEqual(self.tree.maximum()[0], 9)

    def test_items_in_order(self):
        for key in (5, 1, 9, 3, 7, 2, 8, 4, 6):
            self.tree.insert(key, key)
        keys = [key for key, _values in self.tree.items()]
        self.assertEqual(keys, sorted(keys))

    def test_delete(self):
        for key in (5, 1, 9, 3, 7, 2, 8, 4, 6):
            self.tree.insert(key, key)
        self.assertTrue(self.tree.delete(5))
        with self.assertRaises(KeyError):
            self.tree.search(5)
        self.assertEqual(len(self.tree), 8)
        # o restante continua ordenado
        keys = [key for key, _values in self.tree.items()]
        self.assertEqual(keys, sorted(keys))

    def test_height_and_splits_grow_with_inserts(self):
        small = BTree(min_degree=3)
        self.assertEqual(small.height(), 1)
        for key in range(50):
            small.insert(float(key), key)
        self.assertGreaterEqual(small.height(), 2)
        self.assertGreater(small.splits(), 0)

    def test_large_insertion_integrity(self):
        tree = BTree(min_degree=5)
        for key in range(300):
            tree.insert(float(key) * 1.5, key)
        self.assertEqual(len(tree), 300)
        for key in range(300):
            self.assertIn(float(key) * 1.5, tree)


if __name__ == "__main__":
    unittest.main()