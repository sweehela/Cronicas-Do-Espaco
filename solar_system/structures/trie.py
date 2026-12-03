"""Trie (árvore de prefixos) implementada na Parte 2.

Guarda textos (chaves) normalizados e liga cada um a um valor. É a
estrutura por trás da busca por prefixo: "mar" acha Marte, "tit" acha
Titã e Titânia, sem precisar olhar todos os nomes do catálogo — só os
que compartilham aquele começo.

Decisões de implementação:
  - os filhos de cada nó ficam numa Tabela Hash (a nossa da Parte 1),
    chaveada pelo caractere — assim a Trie reutiliza uma estrutura
    própria em vez de um dict do Python;
  - a estrutura mede por dentro quantos nós foram percorridos nas
    buscas (get/search/starts_with), como a interface pedia;
  - chaves são guardadas normalizadas (minúsculas, sem acentos) —
    quem normaliza é o catálogo, a Trie aceita qualquer texto.

Restrição do trabalho: não usa o tipo dict do Python.
"""

from solar_system.structures.hash_table import HashTable
from solar_system.structures.instrumented import Instrumented, Metrics
from solar_system.structures.trie_interface import Trie as TrieInterface


class TrieNode:
    """Um nó da Trie: filhos por caractere + valor se a chave termina aqui."""

    __slots__ = ("children", "value", "has_value")

    def __init__(self):
        self.children = HashTable()
        self.value = None
        self.has_value = False


class Trie(TrieInterface, Instrumented):
    """Trie que mede as próprias métricas por dentro."""

    def __init__(self):
        self._root = TrieNode()
        self._size = 0
        self._nodes_visited = 0

    # ----------------------------------------------------------- internals

    def _walk(self, text, count_visit=True):
        """Desce da raiz seguindo os caracteres; devolve o nó final ou None."""
        node = self._root
        if count_visit:
            self._nodes_visited += 1
        for char in text:
            child = node.children.get_or_default(char)
            if child is None:
                return None
            node = child
            if count_visit:
                self._nodes_visited += 1
        return node

    # -------------------------------------------------------------- public

    def insert(self, key, value):
        """Guarda (ou atualiza) o valor associado ao texto."""
        node = self._root
        for char in str(key):
            child = node.children.get_or_default(char)
            if child is None:
                child = TrieNode()
                node.children.insert(char, child)
            node = child
        if not node.has_value:
            self._size += 1
        node.value = value
        node.has_value = True

    def get(self, key):
        """Devolve o valor da chave completa; KeyError se não existir."""
        node = self._walk(str(key))
        if node is None or not node.has_value:
            raise KeyError(key)
        return node.value

    def get_or_default(self, key, default=None):
        try:
            return self.get(key)
        except KeyError:
            return default

    def search(self, key):
        """True se a chave completa existe no Trie."""
        node = self._walk(str(key))
        return node is not None and node.has_value

    def starts_with(self, prefix):
        """Pares (chave, valor) cujo texto começa com o prefixo."""
        prefix = str(prefix)
        start = self._walk(prefix)
        if start is None:
            return []
        results = []
        stack = [(start, prefix)]
        while stack:
            node, text = stack.pop()
            self._nodes_visited += 1
            if node.has_value:
                results.append((text, node.value))
            for char, child in node.children.items():
                stack.append((child, text + char))
        return results

    def delete(self, key):
        """Remove a chave; devolve True se ela existia.

        Os nós que ficaram sem utilidade (sem valor e sem filhos) são
        podados na volta da recursão.
        """
        key = str(key)

        def _delete(node, depth):
            if depth == len(key):
                if not node.has_value:
                    return False
                node.has_value = False
                node.value = None
                self._size -= 1
                return True
            char = key[depth]
            child = node.children.get_or_default(char)
            if child is None:
                return False
            existed = _delete(child, depth + 1)
            if existed and not child.has_value and len(child.children) == 0:
                node.children.delete(char)
            return existed

        return _delete(self._root, 0)

    def __len__(self):
        return self._size

    def __contains__(self, key):
        return self.search(key)

    # ----------------------------------------------------- instrumentação

    def nodes_visited(self):
        return self._nodes_visited

    def metrics(self):
        m = Metrics()
        m.add("chaves", self._size)
        m.add("nós visitados (acumulado)", self._nodes_visited)
        return m
