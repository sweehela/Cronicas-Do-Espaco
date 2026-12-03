"""Árvore B implementada na Parte 2.

Guarda chaves numéricas ordenadas e liga cada uma a valores. Como o
catálogo inteiro fica em memória, a Árvore B é usada como índice
ordenado dos atributos numéricos (raio, gravidade, temperatura): as
consultas por faixa ("corpos com raio entre 1.000 e 3.000 km") descem
só pelos nós da faixa, sem varrer item por item.

Decisões de implementação:
  - grau mínimo t = 5: cada nó tem no máximo 2t−1 = 9 chaves e, quando
    enche, divide ao meio (o contador de splits mede isso);
  - chaves duplicadas são permitidas — vários corpos compartilham o
    mesmo valor numérico, então cada chave guarda uma LISTA de valores
    (adaptação da interface documentada no README);
  - busca por faixa com poda: range_query desce apenas pelos nós cuja
    janela encosta na faixa pedida;
  - a estrutura mede por dentro a altura e quantas divisões de nós
    aconteceram, como a interface pedia.

Restrição do trabalho: não usa o tipo dict do Python.
"""

from solar_system.structures.btree_interface import BTree as BTreeInterface
from solar_system.structures.instrumented import Instrumented, Metrics

DEFAULT_MIN_DEGREE = 5


class BTreeNode:
    """Um nó da Árvore B: chaves ordenadas, listas de valores e filhos."""

    __slots__ = ("leaf", "keys", "values", "children")

    def __init__(self, leaf=False):
        self.leaf = leaf
        self.keys = []
        self.values = []
        self.children = []

    def _index_of_key(self, key):
        """Posição onde a chave está (ou deveria estar) neste nó."""
        low, high = 0, len(self.keys)
        while low < high:
            middle = (low + high) // 2
            if self.keys[middle] < key:
                low = middle + 1
            else:
                high = middle
        return low


class BTree(BTreeInterface, Instrumented):
    """Árvore B que mede as próprias métricas por dentro."""

    def __init__(self, min_degree=DEFAULT_MIN_DEGREE):
        if min_degree < 2:
            raise ValueError("grau mínimo da Árvore B deve ser >= 2")
        self._t = min_degree
        self._root = BTreeNode(leaf=True)
        self._size = 0
        self._splits = 0

    # ----------------------------------------------------------- internals

    def _split_child(self, parent, index):
        """Divide o filho cheio (2t−1 chaves) em dois nós de t−1."""
        full = parent.children[index]
        right = BTreeNode(leaf=full.leaf)
        parent.keys.insert(index, full.keys[self._t - 1])
        parent.values.insert(index, full.values[self._t - 1])
        parent.children.insert(index + 1, right)

        right.keys = full.keys[self._t:]
        right.values = full.values[self._t:]
        right.children = full.children[self._t:]
        full.keys = full.keys[:self._t - 1]
        full.values = full.values[:self._t - 1]
        full.children = full.children[:self._t]
        self._splits += 1

    # -------------------------------------------------------------- public

    def insert(self, key, value):
        """Insere (número, valor) mantendo a ordem.

        Se a chave já existe, o valor entra na lista dela (duplicatas
        são permitidas).
        """
        key = float(key)
        root = self._root
        if len(root.keys) == 2 * self._t - 1:
            new_root = BTreeNode(leaf=False)
            new_root.children.append(root)
            self._split_child(new_root, 0)
            self._root = new_root
            self._insert_non_full(new_root, key, value)
        else:
            self._insert_non_full(root, key, value)

    def _insert_non_full(self, node, key, value):
        while True:
            index = node._index_of_key(key)
            if index < len(node.keys) and node.keys[index] == key:
                node.values[index].append(value)
                return
            if node.leaf:
                node.keys.insert(index, key)
                node.values.insert(index, [value])
                self._size += 1
                return
            if len(node.children[index].keys) == 2 * self._t - 1:
                self._split_child(node, index)
                if key > node.keys[index]:
                    index += 1
            node = node.children[index]

    def search(self, key):
        """Lista de valores da chave; KeyError se não existir."""
        key = float(key)
        node = self._root
        while node is not None:
            index = node._index_of_key(key)
            if index < len(node.keys) and node.keys[index] == key:
                return node.values[index]
            if node.leaf:
                node = None
            else:
                node = node.children[index]
        raise KeyError(key)

    def contains(self, key):
        try:
            self.search(key)
            return True
        except KeyError:
            return False

    def range_query(self, low, high):
        """Pares (chave, lista de valores) entre low e high (inclusive).

        Percorre a árvore em ordem, podando o que está fora da faixa:
        desce só pelos filhos cuja janela encosta em [low, high].
        """
        low = float(low)
        high = float(high)
        results = []

        def _visit(node):
            # primeiro índice cuja chave é >= low
            i = 0
            while i < len(node.keys) and node.keys[i] < low:
                i += 1
            if node.leaf:
                for j in range(i, len(node.keys)):
                    if node.keys[j] > high:
                        return
                    results.append((node.keys[j], node.values[j]))
                return
            # nó interno: intercala filho, chave, filho, ..., filho
            for j in range(i, len(node.keys)):
                _visit(node.children[j])
                if node.keys[j] > high:
                    return
                results.append((node.keys[j], node.values[j]))
            _visit(node.children[len(node.keys)])

        _visit(self._root)
        return results

    def items(self):
        """Todos os pares (chave, lista de valores) em ordem."""
        return self.range_query(float("-inf"), float("inf"))

    def minimum(self):
        """Par (chave, lista de valores) com a menor chave."""
        node = self._root
        while not node.leaf:
            node = node.children[0]
        if not node.keys:
            raise KeyError("árvore vazia")
        return (node.keys[0], node.values[0])

    def maximum(self):
        """Par (chave, lista de valores) com a maior chave."""
        node = self._root
        while not node.leaf:
            node = node.children[-1]
        if not node.keys:
            raise KeyError("árvore vazia")
        return (node.keys[-1], node.values[-1])

    def delete(self, key):
        """Remove a chave (com todos os seus valores); True se existia."""
        key = float(key)
        existed = self._delete(self._root, key)
        if existed:
            self._size -= 1
            if (not self._root.leaf and not self._root.keys
                    and len(self._root.children) == 1):
                self._root = self._root.children[0]
        return existed

    def _delete(self, node, key):
        index = node._index_of_key(key)
        if index < len(node.keys) and node.keys[index] == key:
            if node.leaf:
                node.keys.pop(index)
                node.values.pop(index)
                return True
            return self._delete_internal(node, index)

        if node.leaf:
            return False
        return self._delete_from_child(node, index, key)

    def _delete_internal(self, node, index):
        """Remove a chave que está num nó interno."""
        left = node.children[index]
        right = node.children[index + 1]
        if len(left.keys) >= self._t:
            predecessor = left
            while not predecessor.leaf:
                predecessor = predecessor.children[-1]
            node.keys[index] = predecessor.keys[-1]
            node.values[index] = predecessor.values[-1]
            return self._delete(left, node.keys[index])
        if len(right.keys) >= self._t:
            successor = right
            while not successor.leaf:
                successor = successor.children[0]
            node.keys[index] = successor.keys[0]
            node.values[index] = successor.values[0]
            return self._delete(right, node.keys[index])
        # os dois filhos têm t−1 chaves: funde ao redor da chave do nó
        merged_key = node.keys.pop(index)
        merged_value = node.values.pop(index)
        left.keys.append(merged_key)
        left.values.append(merged_value)
        left.keys.extend(right.keys)
        left.values.extend(right.values)
        left.children.extend(right.children)
        node.children.pop(index + 1)
        return self._delete(left, merged_key)

    def _delete_from_child(self, node, index, key):
        """Desce para o filho cuidando de filhos com t−1 chaves."""
        child = node.children[index]
        if len(child.keys) >= self._t:
            return self._delete(child, key)

        # pega uma chave emprestada do irmão vizinho, se der
        if index > 0 and len(node.children[index - 1].keys) >= self._t:
            left_brother = node.children[index - 1]
            child.keys.insert(0, node.keys[index - 1])
            child.values.insert(0, node.values[index - 1])
            node.keys[index - 1] = left_brother.keys.pop()
            node.values[index - 1] = left_brother.values.pop()
            if not child.leaf:
                child.children.insert(0, left_brother.children.pop())
            return self._delete(child, key)

        if (index < len(node.children) - 1
                and len(node.children[index + 1].keys) >= self._t):
            right_brother = node.children[index + 1]
            child.keys.append(node.keys[index])
            child.values.append(node.values[index])
            node.keys[index] = right_brother.keys.pop(0)
            node.values[index] = right_brother.values.pop(0)
            if not child.leaf:
                child.children.append(right_brother.children.pop(0))
            return self._delete(child, key)

        # sem irmão com chaves sobrando: funde com um vizinho
        if index > 0:
            return self._merge_children(node, index - 1, key)
        return self._merge_children(node, index, key)

    def _merge_children(self, node, index, key):
        """Funde children[index] com children[index+1] ao redor da chave."""
        left = node.children[index]
        right = node.children[index + 1]
        left.keys.append(node.keys.pop(index))
        left.values.append(node.values.pop(index))
        left.keys.extend(right.keys)
        left.values.extend(right.values)
        left.children.extend(right.children)
        node.children.pop(index + 1)
        return self._delete(left, key)

    def __len__(self):
        return self._size

    def __contains__(self, key):
        return self.contains(key)

    # ----------------------------------------------------- instrumentação

    def height(self):
        """Altura da árvore (raiz = 1)."""
        node = self._root
        levels = 1
        while not node.leaf:
            node = node.children[0]
            levels += 1
        return levels

    def splits(self):
        return self._splits

    def metrics(self):
        m = Metrics()
        m.add("chaves", self._size)
        m.add("altura", self.height())
        m.add("divisões de nós (splits)", self._splits)
        return m
