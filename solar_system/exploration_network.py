"""Rede de exploração: relações entre os corpos e planejamento de operações.

A rede modela o Sistema Solar como um grafo não direcionado e
ponderado:

  - os VÉRTICES são os corpos com órbita conhecida (semieixo maior >
    0): o Sol, os planetas, os planetas anões, asteroides, cometas
    e luas — no snapshot, quase todos os 554;
  - as ARESTAS são rotas de transferência possíveis:
      * hierarquia orbital: cada corpo ligado ao seu "pai" (luas ao
        planeta anfitrião; o resto ao Sol);
      * rotas diretas entre planetas vizinhos em distância (manobras
        de Hohmann curtas), que criam ciclos e rotas alternativas;
  - o PESO de uma aresta (u, v) é o custo de combustível da
    transferência de ida e volta entre as duas órbitas:
        w(u,v) = 2 x |dist_sol(u) − dist_sol(v)|
    (luas usam a distância heliocêntrica do anfitrião somada à sua);
  - a CAPACIDADE de uma aresta é a tonelagem por ciclo de transferência:
    rotas curtas sustentam mais viagens de carga,
        cap(u,v) = max(1, 30 / (1 + w(u,v)))

Funcionalidades (Seção 5 do enunciado):
  5.1 planejamento de deslocamentos  -> shortest_path (Dijkstra)
  5.2 organização de atividades      -> ActivityNetwork (ordenação
       topológica com detecção de ciclos, algoritmo de Kahn)
  5.3 planejamento de conexões       -> minimum_spanning_tree (Kruskal)
  5.4 transferência de recursos      -> max_flow (Edmonds-Karp)
  5.5 análise das relações           -> analysis (componentes, ciclos,
       pontos de articulação e hubs)

Nota: o enunciado autorizava bibliotecas de alto nível para os grafos,
mas preferimos implementar os algoritmos na mão — o sistema inteiro
segue a restrição da Parte 1 de não usar dict, e assim as complexidades
ficam explícitas no código e no relatório.

Restrição do trabalho: não usa o tipo dict do Python.
"""

import heapq

from solar_system.mission_planner import MissionPlanner
from solar_system.structures.hash_table import HashTable


class UnionFind:
    """Estrutura de conjuntos disjuntos (para Kruskal e componentes)."""

    __slots__ = ("parent", "rank")

    def __init__(self, size):
        self.parent = list(range(size))
        self.rank = [0] * size

    def find(self, item):
        root = item
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[item] != root:  # compressão de caminho
            self.parent[item], item = root, self.parent[item]
        return root

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        return True


class ExplorationNetwork:
    """Grafo do Sistema Solar com rotas, custos e capacidades."""

    CAPACITY_BASE = 30.0

    def __init__(self, catalog):
        self._catalog = catalog
        self._planner = MissionPlanner(catalog)
        self._ids = []            # índice -> id do corpo
        self._bodies = []        # índice -> corpo
        self._index_of = HashTable()   # id -> índice
        self._dist = []           # índice -> distância heliocêntrica (UA)
        self._adjacency = []     # índice -> lista de (vizinho, peso, cap)
        self._edges = []         # (u, v, peso, capacidade)
        self._build()

    # ----------------------------------------------------------- construção

    def _build(self):
        # o Sol é a raiz: distância 0, mas entra na rede
        for body in self._catalog.all():
            if body.body_type == "Star":
                self._index_of.insert(body.id, len(self._ids))
                self._ids.append(body.id)
                self._bodies.append(body)
                self._dist.append(0.0)
                break
        # os demais corpos entram se têm órbita conhecida
        for body in self._catalog.all():
            if body.body_type == "Star":
                continue
            distance = self._planner.effective_distance_au(body)
            if distance <= 0.0:
                continue
            self._index_of.insert(body.id, len(self._ids))
            self._ids.append(body.id)
            self._bodies.append(body)
            self._dist.append(distance)
        count = len(self._ids)
        self._adjacency = [[] for _ in range(count)]

        # hierarquia orbital: luas -> anfitrião, o resto -> Sol
        for index, body in enumerate(self._bodies):
            if body.around_planet_id:
                host_index = self._index_of.get_or_default(
                    body.around_planet_id, -1)
            else:
                host_index = self._index_of.get_or_default("soleil", -1)
            if host_index < 0 or host_index == index:
                continue
            self._add_edge(index, host_index)

        # rotas diretas entre planetas vizinhos em distância (criam
        # ciclos e alternativas de rota que não passam pelo Sol)
        planets = [i for i, body in enumerate(self._bodies)
                   if body.is_planet]
        planets.sort(key=lambda i: self._dist[i])
        for first, second in zip(planets, planets[1:]):
            self._add_edge(first, second)

    def _add_edge(self, u, v):
        weight = 2.0 * abs(self._dist[u] - self._dist[v])
        capacity = max(1, int(round(self.CAPACITY_BASE / (1.0 + weight))))
        self._adjacency[u].append((v, weight, capacity))
        self._adjacency[v].append((u, weight, capacity))
        self._edges.append((u, v, weight, capacity))

    # ------------------------------------------------------------- consultas

    def resolve(self, identifier):
        """Índice na rede de um corpo (por id ou nome); None se fora."""
        body = self._catalog.locate(identifier)
        if body is None:
            return None
        return self._index_of.get_or_default(body.id)

    def size(self):
        return len(self._ids)

    def edge_count(self):
        return len(self._edges)

    def body_of(self, index):
        return self._bodies[index]

    def distance_au(self, index):
        return self._dist[index]

    # ---------------------------------------- 5.1 deslocamentos (Dijkstra)

    def shortest_path(self, origin, destination, avoid=()):
        """Percurso de menor custo de origin a destination (índices).

        avoid é uma coleção de índices proibidos (zonas interditas).
        Devolve (corpos do percurso, custo acumulado) ou None se não
        existir percurso viável.
        """
        if origin is None or destination is None:
            return None
        if origin == destination:
            return ([self._bodies[origin]], 0.0)
        if origin in avoid or destination in avoid:
            return None
        total = len(self._ids)
        visited = [False] * total
        distance = [float("inf")] * total
        previous = [-1] * total
        distance[origin] = 0.0
        queue = [(0.0, origin)]
        while queue:
            cost, node = heapq.heappop(queue)
            if visited[node]:
                continue
            visited[node] = True
            if node == destination:
                break
            for neighbor, weight, _cap in self._adjacency[node]:
                if neighbor in avoid or visited[neighbor]:
                    continue
                candidate = cost + weight
                if candidate < distance[neighbor]:
                    distance[neighbor] = candidate
                    previous[neighbor] = node
                    heapq.heappush(queue, (candidate, neighbor))
        if distance[destination] == float("inf"):
            return None
        path = []
        node = destination
        while node != -1:
            path.append(self._bodies[node])
            node = previous[node]
        path.reverse()
        return (path, distance[destination])

    # --------------------------------------- 5.3 conexões (Kruskal / MST)

    def minimum_spanning_tree(self, subset=None):
        """Árvore geradora de custo mínimo (Kruskal).

        subset=None usa a rede inteira; senão, uma lista de índices.
        Devolve (arestas escolhidas [(corpo_u, corpo_v, peso)], custo).
        """
        if subset is None:
            nodes = list(range(len(self._ids)))
            node_set = None
        else:
            nodes = list(subset)
            node_set = set(nodes)
        position = HashTable()
        for slot, index in enumerate(nodes):
            position.insert(index, slot)
        uf = UnionFind(len(nodes))
        edges = []
        for u, v, weight, _cap in sorted(self._edges,
                                         key=lambda e: e[2]):
            if node_set is not None and (u not in node_set
                                         or v not in node_set):
                continue
            if uf.union(position.get(u), position.get(v)):
                edges.append((self._bodies[u], self._bodies[v], weight))
        total = sum(weight for _u, _v, weight in edges)
        return (edges, total, nodes)

    # --------------------------------- 5.4 transferências (Edmonds-Karp)

    def max_flow(self, origin, destination):
        """Fluxo máximo de origin a destination (índices).

        Devolve (valor do fluxo, arestas usadas [(corpo_u, corpo_v,
        fluxo)]). Edmonds-Karp: caminhos aumentantes por BFS sobre a
        matriz de capacidades residuais.
        """
        if origin is None or destination is None or origin == destination:
            return (0, [])
        total = len(self._ids)
        residual = [[0] * total for _ in range(total)]
        for u, v, _weight, capacity in self._edges:
            residual[u][v] += capacity
            residual[v][u] += capacity
        value = 0
        while True:
            # BFS procura um caminho com capacidade residual
            previous = [-1] * total
            previous[origin] = origin
            queue = [origin]
            head = 0
            while head < len(queue) and previous[destination] == -1:
                node = queue[head]
                head += 1
                for neighbor, _weight, _cap in self._adjacency[node]:
                    if previous[neighbor] == -1 and residual[node][neighbor] > 0:
                        previous[neighbor] = node
                        queue.append(neighbor)
            if previous[destination] == -1:
                break
            # gargalo do caminho encontrado
            bottleneck = float("inf")
            node = destination
            while node != origin:
                node_from = previous[node]
                bottleneck = min(bottleneck, residual[node_from][node])
                node = node_from
            node = destination
            while node != origin:
                node_from = previous[node]
                residual[node_from][node] -= bottleneck
                residual[node][node_from] += bottleneck
                node = node_from
            value += bottleneck
        used = []
        for u, v, _weight, capacity in self._edges:
            pushed = capacity - residual[u][v]
            if pushed > 0:
                used.append((self._bodies[u], self._bodies[v], pushed))
        return (value, used)

    # ------------------------------------------- 5.5 análise das relações

    def analysis(self):
        """Componentes, ciclos, pontos de articulação e hubs da rede.

        Os pontos de articulação (cuja remoção desconecta a rede) são
        os gargalos logísticos de uma missão; o número de ciclos
        independentes mede quantas rotas redundantes existem; os hubs
        (mais conexões) são os candidatos naturais a base de apoio.

        Devolve uma lista de pares (nome, valor), sem usar dict.
        """
        total = len(self._ids)
        base = UnionFind(total)
        for u, v, _w, _c in self._edges:
            base.union(u, v)
        roots = set()
        for i in range(total):
            roots.add(base.find(i))
        components = len(roots)
        independent_cycles = len(self._edges) - total + components

        # pontos de articulação: a remoção AUMENTA o número de
        # componentes entre os corpos restantes
        articulation = []
        degrees = [len(neighbors) for neighbors in self._adjacency]
        for candidate in range(total):
            if degrees[candidate] == 0:
                continue
            without = UnionFind(total)
            for u, v, _w, _c in self._edges:
                if u != candidate and v != candidate:
                    without.union(u, v)
            remaining_roots = set()
            for i in range(total):
                if i != candidate:
                    remaining_roots.add(without.find(i))
            if len(remaining_roots) > components:
                articulation.append(candidate)

        hubs = sorted(range(total), key=lambda i: (-degrees[i], self._ids[i]))
        report = [
            ("corpos na rede", total),
            ("ligações", len(self._edges)),
            ("componentes conexos", components),
            ("ciclos independentes", independent_cycles),
            ("pontos de articulação",
             [self._bodies[i] for i in articulation]),
            ("maiores hubs",
             [(self._bodies[i], degrees[i]) for i in hubs[:5]]),
        ]
        return report


class ActivityNetwork:
    """5.2: sequência válida de atividades com dependências (Kahn)."""

    @staticmethod
    def build_from_plan(plan, catalog=None):
        """Deriva as atividades de um plano de missões.

        Para cada destino escolhido: mapear -> pousar -> coletar
        amostras. Antes de tudo, montar a frota; depois de tudo, o
        relatório final (que espera TODAS as amostras). As missões
        de destinos diferentes podem rodar em paralelo — a ordem
        topológica decide. Devolve (atividades [(id, descrição)],
        dependências [(antes, depois)]).
        """
        activities = [("montar_frota", "Montar a frota e abastecer")]
        dependencies = []
        samples = []
        for candidate in plan.selected:
            body = candidate.body
            map_id = "mapear_{0}".format(body.id)
            land_id = "pousar_{0}".format(body.id)
            sample_id = "amostras_{0}".format(body.id)
            activities.append((map_id, "Mapear o destino {0}"
                               .format(body.english_name or body.name)))
            activities.append((land_id, "Pousar em {0}"
                               .format(body.english_name or body.name)))
            activities.append((sample_id, "Coletar amostras de {0}"
                               .format(body.english_name or body.name)))
            dependencies.append(("montar_frota", map_id))
            dependencies.append((map_id, land_id))
            dependencies.append((land_id, sample_id))
            samples.append(sample_id)
        activities.append(("relatorio_final",
                           "Consolidar o relatório científico"))
        for sample_id in samples:
            dependencies.append((sample_id, "relatorio_final"))
        if not samples:
            dependencies.append(("montar_frota", "relatorio_final"))
        return (activities, dependencies)

    @staticmethod
    def topological_order(activities, dependencies):
        """Ordem válida de execução (algoritmo de Kahn).

        Devolve (ordem [(id, descrição)], None) se der certo; senão
        (parcial, bloqueadas) — as atividades presas num ciclo ou
        dependendo dele.
        """
        known = HashTable()
        for activity_id, _label in activities:
            known.insert(activity_id, True)
        for before, after in dependencies:
            if not known.contains(before) or not known.contains(after):
                unknown = [name for name in (before, after)
                           if not known.contains(name)]
                raise ValueError(
                    "dependência menciona atividade desconhecida: {0}"
                    .format(", ".join(unknown)))

        incoming = HashTable()   # atividade -> lista de prerequisite
        outgoing = HashTable()   # atividade -> lista de dependentes
        degree = HashTable()     # atividade -> quantos prerequisites faltam
        for activity_id, _label in activities:
            incoming.insert(activity_id, [])
            outgoing.insert(activity_id, [])
            degree.insert(activity_id, 0)
        for before, after in dependencies:
            incoming.get(after).append(before)
            outgoing.get(before).append(after)
            degree.insert(after, degree.get(after) + 1)

        ready = [activity_id for activity_id, _label in activities
                 if degree.get(activity_id) == 0]
        order = []
        head = 0
        while head < len(ready):
            activity_id = ready[head]
            head += 1
            order.append(activity_id)
            for dependent in outgoing.get(activity_id):
                degree.insert(dependent, degree.get(dependent) - 1)
                if degree.get(dependent) == 0:
                    ready.append(dependent)
        labels = HashTable()
        for activity_id, label in activities:
            labels.insert(activity_id, label)
        if len(order) < len(activities):
            blocked = [activity_id for activity_id, _label in activities
                       if degree.get(activity_id) > 0]
            return (None, blocked)
        return ([(aid, labels.get(aid)) for aid in order], None)
