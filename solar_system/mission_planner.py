"""Opção A: Planejamento e Triagem de Missões (otimização logística).

A agência de exploração tem recursos limitados (combustível) e um número
máximo de missões. Cada destino possível tem um custo (viagem de ida e
volta + pouso) e um benefício científico. O sistema atua como um filtro
inteligente de prioridades usando duas abordagens:

  - estratégia gulosa (Parte 1): ratio = benefício / custo; os
    candidatos são processados em ordem decrescente de ratio e cada um
    é aceito se ainda cabe nos recursos;

  - programação dinâmica (Parte 2): knapsack 0/1 com DUAS restrições
    (combustível e número de missões) e, opcionalmente, uma terceira
    (no máximo uma lua por planeta anfitrião — só cabe uma missão de
    mapeamento por janela de lançamento). A PD acha a solução ÓTIMA.

Custo (unidades de combustível):
  custo = 2 * distância_efetiva_UA + 0,35 * gravidade
  - ida e volta: 2 x distância até o Sol (para luas, soma a distância
    do planeta anfitrião);
  - pouso/decolagem: proporcional à gravidade do destino.

Benefício (pontos científicos):
  - base por tipo: Planeta 50, Planeta Anão 40, Lua 30, Cometa 20,
    Asteroide 15, Estrela 10;
  - +15 se a temperatura está na zona habitável (223 a 323 K);
  - +10 se o raio médio é maior ou igual a 1.000 km;
  - +10 se a densidade é maior ou igual a 5,0 g/cm³.

Sobre a PD (detalhes no README):
  - o combustível é discretizado em unidades (granularidade); cada
    custo é arredondado PARA CIMA para nunca estourar o orçamento real;
  - dp[b][m] = melhor benefício usando até b unidades de combustível
    e até m missões; processado por grupos (anfitriões) quando a
    restrição de "uma lua por anfitrião" está ativa;
  - complexidade O(n · U · M), com U = unidades de combustível.
"""

import math
from array import array
from dataclasses import dataclass

from solar_system.catalog import Catalog

TYPE_BASE_BENEFIT = {
    "Planet": 50,
    "Dwarf Planet": 40,
    "Moon": 30,
    "Comet": 20,
    "Asteroid": 15,
    "Star": 10,
}

HABITABLE_MIN_K = 223.0
HABITABLE_MAX_K = 323.0
LANDING_FUEL_FACTOR = 0.35
LARGE_RADIUS_KM = 1000.0
METALLIC_DENSITY = 5.0


@dataclass
class Candidate:
    """Um destino possível com seu custo, benefício e ratio."""

    body: object
    cost: float
    benefit: float

    @property
    def ratio(self):
        return self.benefit / self.cost if self.cost > 0 else 0.0


@dataclass
class MissionPlan:
    """Resultado do planejamento: destinos escolhidos e recursos gastos."""

    candidates: list
    selected: list
    used_cost: float
    total_benefit: float
    remaining_cost: float

    def missions_used(self):
        return len(self.selected)


class MissionPlanner:
    """Planeja missões usando a estratégia gulosa."""

    def __init__(self, catalog):
        self._catalog = catalog

    # ------------------------------------------------------------------ custos

    def effective_distance_au(self, body):
        """Distância até o Sol (luas somam a distância do anfitrião)."""
        if body.around_planet_id:
            host = self._catalog.host_of(body)
            if host is not None:
                return host.distance_au + body.distance_au
        return body.distance_au

    @staticmethod
    def compute_cost(body, distance_au):
        return 2.0 * distance_au + LANDING_FUEL_FACTOR * (body.gravity or 0.0)

    @staticmethod
    def compute_benefit(body):
        score = TYPE_BASE_BENEFIT.get(body.body_type, 0)
        if (body.has_temperature()
                and HABITABLE_MIN_K <= body.avg_temp_k <= HABITABLE_MAX_K):
            score += 15
        if body.mean_radius_km and body.mean_radius_km >= LARGE_RADIUS_KM:
            score += 10
        if body.density and body.density >= METALLIC_DENSITY:
            score += 10
        return score

    def candidates(self, exclude_star=True):
        """Monta a lista de destinos possíveis com custo e benefício."""
        result = []
        for body in self._catalog.all():
            if exclude_star and body.body_type == "Star":
                continue
            distance = self.effective_distance_au(body)
            if distance <= 0.0:
                continue
            result.append(Candidate(
                body=body,
                cost=self.compute_cost(body, distance),
                benefit=self.compute_benefit(body),
            ))
        return result

    # ------------------------------------------------------------------ guloso

    def plan_greedy(self, budget, max_missions, exclude_star=True,
                    candidates=None):
        """Seleção gulosa: pega primeiro os de maior ratio benefício/custo.

        Regra: o candidato entra se o combustível restante permite e se
        ainda não bateu o limite de missões.
        """
        if candidates is None:
            candidates = self.candidates(exclude_star)
        ordered = sorted(
            candidates,
            key=lambda c: (-c.ratio, c.cost),
        )
        selected = []
        used = 0.0
        for candidate in ordered:
            if len(selected) >= max_missions:
                break
            if used + candidate.cost <= budget:
                selected.append(candidate)
                used += candidate.cost
        total_benefit = sum(c.benefit for c in selected)
        return MissionPlan(ordered, selected, used, total_benefit,
                           budget - used)

    # ------------------------------------------------------- comparação ótima

    def plan_optimal(self, budget, max_missions, exclude_star=True,
                     candidates=None):
        """A melhor solução possível, testando todas as combinações.

        Só funciona com até 20 candidatos (testar todas as combinações
        fica inviável com mais que isso). Serve para comparar com o
        guloso e mostrar onde ele erra.
        """
        if candidates is None:
            candidates = self.candidates(exclude_star)
        if len(candidates) > 20:
            raise ValueError(
                "Muitos candidatos para testar todas as combinações "
                "(máx. 20): {0}".format(len(candidates)))
        best = MissionPlan(candidates, [], 0.0, 0.0, budget)
        limit = 1 << len(candidates)
        for mask in range(limit):
            if bin(mask).count("1") > max_missions:
                continue
            used = 0.0
            benefit = 0.0
            for i, candidate in enumerate(candidates):
                if mask & (1 << i):
                    used += candidate.cost
                    benefit += candidate.benefit
            if used <= budget and benefit > best.total_benefit:
                chosen = [candidates[i] for i in range(len(candidates))
                          if mask & (1 << i)]
                best = MissionPlan(candidates, chosen, used, benefit,
                                   budget - used)
        return best

    # ------------------------------------------ programação dinâmica (Parte 2)

    # teto de unidades de combustível na discretização (limite a memória)
    DP_MAX_UNITS = 1000

    def _dp_groups(self, candidates, one_per_host):
        """Índices dos candidatos separados em grupos para a PD.

        Com one_per_host=True, as luas do mesmo anfitrião formam um
        grupo (a PD escolhe no máximo uma de cada); todo o resto é
        grupo individual. Sem a restrição, cada candidato é um grupo.
        """
        if not one_per_host:
            return [[index] for index in range(len(candidates))]
        from solar_system.structures.hash_table import HashTable
        groups = []
        hosts = HashTable()
        for index, candidate in enumerate(candidates):
            host_id = candidate.body.around_planet_id
            if host_id:
                indices = hosts.get_or_default(host_id)
                if indices is None:
                    indices = []
                    hosts.insert(host_id, indices)
                    groups.append(indices)
                indices.append(index)
            else:
                groups.append([index])
        return groups

    def plan_dp(self, budget, max_missions, exclude_star=True,
                candidates=None, granularity=0.1, one_per_host=False):
        """Knapsack 0/1 com PD: solução ótima com 2 ou 3 restrições.

        Restrições:
          1. combustível total <= orçamento (discretizado em unidades,
             custo arredondado para CIMA — nunca estoura o orçamento
             real);
          2. número de missões <= max_missions;
          3. (opcional) no máximo uma lua por planeta anfitrião.

        dp[b][m] guarda o melhor benefício com EXATAMENTE b unidades de
        combustível e EXATAMENTE m missões (semântica "exata", que deixa
        a reconstrução sem ambiguidade). Guardamos a tabela de cada
        grupo para reconstruir a solução depois.
        """
        if candidates is None:
            candidates = self.candidates(exclude_star)
        candidates = list(candidates)
        empty = MissionPlan(candidates, [], 0.0, 0.0, budget)
        if budget <= 0.0 or max_missions <= 0 or not candidates:
            return empty

        unit = max(float(granularity), budget / self.DP_MAX_UNITS)
        capacity = max(1, int(budget / unit))
        missions = int(max_missions)
        row = missions + 1

        # custo em unidades de cada candidato (sempre >= 1)
        units_of = []
        for candidate in candidates:
            if candidate.cost > budget:
                units_of.append(capacity + 1)  # não cabe: fora do alcance
            else:
                units = int(math.ceil(candidate.cost / unit - 1e-9))
                units_of.append(min(max(units, 1), capacity))

        # camada inicial: só o estado (0 combustível, 0 missões) vale 0
        layer = array("f", [-1.0]) * ((capacity + 1) * row)
        layer[0] = 0.0

        groups = self._dp_groups(candidates, one_per_host)
        layers = [layer]
        for group in groups:
            previous = layers[-1]
            current = array("f", previous)
            for index in group:
                units = units_of[index]
                if units > capacity:
                    continue
                benefit = candidates[index].benefit
                stride = units * row
                # cada candidato é lido da camada anterior: entra 1x
                for b in range(capacity, units - 1, -1):
                    base = b * row
                    source = base - stride
                    for m in range(missions, 0, -1):
                        old = previous[source + m - 1]
                        if old >= 0.0:
                            value = old + benefit
                            if value > current[base + m]:
                                current[base + m] = value
            layers.append(current)

        # melhor estado final: varre toda a última camada
        final = layers[-1]
        best_b = 0
        best_m = 0
        best_value = 0.0
        for b in range(capacity + 1):
            base = b * row
            for m in range(missions + 1):
                value = final[base + m]
                if value > best_value:
                    best_value = value
                    best_b = b
                    best_m = m

        # reconstrução: caminha os grupos de trás para frente
        selected = []
        b = best_b
        m = best_m
        for gi in range(len(groups) - 1, -1, -1):
            if m <= 0:
                break
            before = layers[gi]
            after = layers[gi + 1]
            if after[b * row + m] == before[b * row + m]:
                continue  # este grupo não contribuiu com nada
            # descobre qual membro do grupo entrou na solução
            for index in groups[gi]:
                units = units_of[index]
                if units > b:
                    continue
                source = (b - units) * row + m - 1
                old = before[source]
                if old >= 0.0 and abs(old + candidates[index].benefit
                                      - after[b * row + m]) < 1e-6:
                    selected.append(candidates[index])
                    b -= units
                    m -= 1
                    break
        selected.reverse()

        used = sum(c.cost for c in selected)
        benefit = sum(c.benefit for c in selected)
        if used > budget + 1e-9 or len(selected) > max_missions:
            # salvaguarda: nunca deveria acontecer (custos arredondados
            # para cima), mas o sistema não entrega plano inviável
            return empty
        return MissionPlan(candidates, selected, used, benefit,
                           budget - used)
