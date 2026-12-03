"""Testes da Trie (Parte 2): inserção, busca por prefixo, remoção e métrica."""

import unittest

from solar_system.structures.trie import Trie


class TestTrie(unittest.TestCase):

    def setUp(self):
        self.trie = Trie()

    def test_insert_and_get(self):
        self.trie.insert("marte", 1)
        self.trie.insert("mars", 2)
        self.assertEqual(self.trie.get("marte"), 1)
        self.assertEqual(self.trie.get("mars"), 2)
        self.assertEqual(len(self.trie), 2)

    def test_missing_key_raises(self):
        with self.assertRaises(KeyError):
            self.trie.get("inexistente")

    def test_search(self):
        self.trie.insert("saturno", 10)
        self.assertTrue(self.trie.search("saturno"))
        self.assertFalse(self.trie.search("satur"))

    def test_starts_with(self):
        for nome in ("mars", "margaret", "mimas", "miranda", "terre"):
            self.trie.insert(nome, nome.upper())
        achados = [key for key, _value in self.trie.starts_with("mar")]
        self.assertEqual(set(achados), {"mars", "margaret"})
        achados2 = [key for key, _value in self.trie.starts_with("mi")]
        self.assertEqual(set(achados2), {"mimas", "miranda"})

    def test_starts_with_empty_prefix_returns_all(self):
        for nome in ("io", "ida", "iapetus"):
            self.trie.insert(nome, nome)
        # todo texto começa com prefixo vazio: devolve todas as chaves
        self.assertEqual(len(self.trie.starts_with("")), 3)

    def test_update_value(self):
        self.trie.insert("titan", 1)
        self.trie.insert("titan", 2)
        self.assertEqual(self.trie.get("titan"), 2)
        self.assertEqual(len(self.trie), 1)

    def test_delete(self):
        self.trie.insert("europa", 1)
        self.trie.insert("europe", 2)  # partilha o prefixo "euro"
        self.assertTrue(self.trie.delete("europa"))
        self.assertFalse(self.trie.search("europa"))
        self.assertTrue(self.trie.search("europe"))
        self.assertEqual(len(self.trie), 1)
        self.assertFalse(self.trie.delete("europa"))

    def test_nodes_visited_metric(self):
        for nome in ("marte", "mimas", "miranda", "mercure"):
            self.trie.insert(nome, 1)
        antes = self.trie.nodes_visited()
        self.trie.search("mimas")
        depois = self.trie.nodes_visited()
        self.assertGreater(depois, antes)

    def test_prefix_not_present(self):
        for nome in ("mars", "mercure"):
            self.trie.insert(nome, 1)
        self.assertEqual(self.trie.starts_with("zzzz"), [])


if __name__ == "__main__":
    unittest.main()