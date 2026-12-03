"""Crônicas do Espaço: linha de comandos do sistema.

Comandos da Parte 1:
    info           Resumo do catálogo e métricas das estruturas
    localizar      Achar um corpo por id ou nome
    buscar         Buscar por texto nos nomes (substring)
    listar         Listar corpos por filtros (tipo, gravidade, raio, ...)
    plan           Planejar missões (estratégia gulosa)
    comparar       Guloso vs. melhor possível (força bruta)
    observatorio   Posições dos corpos no céu a partir de um lugar

Comandos da Parte 2:
    prefixo        Buscar por PREFIXO do nome (Trie)
    otimizar       Planejar missões com PD (knapsack 0/1, solução ótima)
    rota           Percurso de menor custo entre dois corpos (Dijkstra)
    sequenciar     Sequência válida de atividades (ordenação topológica)
    conectar       Infraestrutura de menor custo (árvore geradora, Kruskal)
    transferir     Fluxo máximo de recursos entre dois pontos (Edmonds-Karp)
    analisar       Componentes, ciclos, pontos de articulação e hubs da rede
    duelo          Disputa entre duas naves (Minimax com poda alfa-beta)
"""

import argparse
import sys

from solar_system.catalog import Catalog, Criteria, _pt_names_for
from solar_system.data_acquisition import SolarSystemData
from solar_system.exploration_network import ActivityNetwork, ExplorationNetwork
from solar_system.fleet_combat import MAX_PLIES, Ship, simulate
from solar_system.mission_planner import MissionPlanner
from solar_system.observatory import Observatory


def _configure_console():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


# ------------------------------------------------- funções de ajuda

def print_table(headers, rows):
    widths = [len(str(header)) for header in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))
    separator = "  ".join("-" * width for width in widths)
    format_str = "  ".join("{{:<{0}}}".format(width) for width in widths)
    print(format_str.format(*[str(h) for h in headers]))
    print(separator)
    for row in rows:
        print(format_str.format(*[str(cell) for cell in row]))


def _banner(title):
    print("")
    print("=" * 72)
    print("  " + title)
    print("=" * 72)


def _load_catalog(offline=False):
    """Carrega os dados (da internet ou do snapshot) e o catálogo.

    Se a API não estiver acessível (sem chave, sem rede), cai no
    snapshot local e mostra as métricas das três estruturas.
    """
    source = "snapshot local (Nível 2/offline)" if offline else \
        "API Solar System openData (Nível 1/dinâmico)"
    print("[aquisição] Carregando dados a partir de {0}...".format(source))
    data = SolarSystemData()
    try:
        bodies = data.fetch_bodies(offline=offline)
    except Exception as exc:
        if offline:
            raise
        print("[aquisição] API indisponível ({0}); tentando o snapshot."
              .format(exc))
        bodies = data.fetch_bodies(offline=True)
    catalog = Catalog()
    catalog.load(bodies)
    print("[aquisição] {0} corpos celestes mapeados a modelos internos."
          .format(len(bodies)))
    print("[Tabela Hash] {0}".format(catalog.index_metrics()))
    print("[Trie] {0}".format(catalog.trie_metrics()))
    for attribute, report in catalog.btree_metrics():
        print("[Árvore B / {0}] {1}".format(attribute, report))
    return data, catalog


def _display_name(body):
    """Nome para mostrar: português se tiver, senão inglês, senão o original."""
    pt = _pt_names_for(body.id)
    if pt:
        return pt[0]
    return body.english_name or body.name


def _body_table_row(body, catalog):
    host = catalog.host_of(body)
    return [
        body.id,
        _display_name(body),
        body.body_type,
        "sim" if body.is_planet else "não",
        host.id if host else "-",
        "{0:.3f}".format(body.distance_au),
        body.gravity if body.gravity else "-",
        body.avg_temp_k if body.has_temperature() else "-",
    ]


def _list_bodies(catalog, bodies, title):
    _banner(title)
    if not bodies:
        print("Sem resultados.")
        return
    headers = ["id", "nome", "tipo", "planeta", "anfitrião", "dist(UA)",
               "gravidade", "temp(K)"]
    rows = [_body_table_row(body, catalog) for body in bodies]
    print_table(headers, rows)
    print("Total: {0} corpos.".format(len(bodies)))


# ------------------------------------------------- comandos do programa

def cmd_info(args, data, catalog):
    _banner("Resumo do universo: Solar System openData")
    print("Corpos no catálogo: {0}".format(len(catalog)))
    counts = catalog.count_by_type()
    for body_type, count in sorted(counts.items(),
                                    key=lambda pair: pair[1], reverse=True):
        print("  - {0}: {1}".format(body_type, count))
    print("")
    if args.offline:
        print("Contagens oficiais (GET /knowncount): indisponíveis em modo offline.")
        return
    print("Contagens oficiais de objetos conhecidos (GET /knowncount):")
    try:
        known = data.fetch_known_counts()
    except Exception as exc:
        print("Não disponíveis sem conexão ({0}).".format(exc))
        return
    rows = [[entry.category, entry.count, entry.update_date]
            for entry in known]
    print_table(["categoria", "quantidade conhecida", "atualização"], rows)


def cmd_locate(args, data, catalog):
    body = catalog.locate(args.id)
    if body is None:
        print("Não foi encontrado nenhum corpo com id/nome '{0}'.".format(args.id))
        return 1
    if not args.offline:
        try:
            fresh = data.fetch_body(body.id)
            if fresh is not None and fresh.id:
                body = fresh
        except Exception:
            pass
    _banner("Ficha do corpo celeste")
    host = catalog.host_of(body)
    pt_name = _pt_names_for(body.id)
    rows = [
        ["id", body.id],
        ["nome (português)", pt_name[0] if pt_name else "-"],
        ["nome (original)", body.name],
        ["nome inglês", body.english_name],
        ["tipo", body.body_type],
        ["é planeta", "sim" if body.is_planet else "não"],
        ["anfitrião", _display_name(host) if host else "-"],
        ["luas", ", ".join(body.moons[:8]) + ("..." if len(body.moons) > 8 else "")],
        ["semieixo maior (km)", "{0:,.0f}".format(body.semimajor_axis_km) if body.semimajor_axis_km else "-"],
        ["distância média (UA)", "{0:.3f}".format(body.distance_au) if body.distance_au else "-"],
        ["excentricidade", body.eccentricity],
        ["inclinação (°)", body.inclination_deg],
        ["massa (kg)", "{0:.3e}".format(body.mass_kg) if body.mass_kg else "-"],
        ["densidade (g/cm3)", body.density if body.density else "-"],
        ["gravidade (m/s2)", body.gravity if body.gravity else "-"],
        ["vel. escape (m/s)", body.escape_velocity if body.escape_velocity else "-"],
        ["raio médio (km)", "{0:,.1f}".format(body.mean_radius_km) if body.mean_radius_km else "-"],
        ["período orbital (dias)", body.sideral_orbit_days if body.sideral_orbit_days else "-"],
        ["temperatura média (K)", body.avg_temp_k if body.has_temperature() else "-"],
        ["descoberto por", body.discovered_by or "-"],
        ["data de descobrimento", body.discovery_date or "-"],
    ]
    print_table(["atributo", "valor"], rows)


def cmd_search(args, data, catalog):
    results = catalog.search_name(args.texto)
    _list_bodies(catalog, results,
                 "Busca por nome que contém: '{0}'".format(args.texto))


def cmd_prefix(args, data, catalog):
    results = catalog.search_prefix(args.texto)
    _list_bodies(catalog, results,
                 "Busca por prefixo de nome (Trie): '{0}'".format(args.texto))
    print("Trie — nós visitados nesta busca: {0}"
          .format(catalog._name_trie.nodes_visited()))


def cmd_list(args, data, catalog):
    criteria = Criteria(
        body_type=args.tipo,
        host_id=args.anfitriao,
        min_gravity=args.gravidade_min,
        max_gravity=args.gravidade_max,
        min_radius=args.raio_min,
        max_radius=args.raio_max,
        min_temp_k=args.temp_k_min,
        max_temp_k=args.temp_k_max,
        min_mass=args.massa_min,
        max_mass=args.massa_max,
        discovered_by=args.descobridor,
        has_discovery=args.descoberto,
    )
    results = catalog.list_bodies(criteria)
    _list_bodies(catalog, results, "Listado por critérios")


def _print_plan(plan, title, budget, max_missions=None):
    _banner(title)
    if not plan.selected:
        print("Nenhum destino selecionado (recursos insuficientes).")
        return
    headers = ["id", "nome", "tipo", "dist(UA)", "custo", "benefício", "ratio"]
    rows = [[
        c.body.id,
        _display_name(c.body),
        c.body.body_type,
        "{0:.3f}".format(c.body.distance_au),
        "{0:.2f}".format(c.cost),
        c.benefit,
        "{0:.3f}".format(c.ratio),
    ] for c in plan.selected]
    print_table(headers, rows)
    print("")
    if max_missions is not None:
        print("Missões selecionadas: {0} (limite {1})"
              .format(plan.missions_used(), max_missions))
    print("Combustível utilizado: {0:.2f} / {1} | restante: {2:.2f}"
          .format(plan.used_cost, budget, plan.remaining_cost))
    print("Benefício científico total: {0}".format(plan.total_benefit))


def cmd_plan(args, data, catalog):
    planner = MissionPlanner(catalog)
    plan = planner.plan_greedy(args.orcamento, args.max,
                               exclude_star=not args.incluir_estrela)
    _print_plan(plan,
                "Plano de missões (estratégia gulosa: ratio benefício/custo)",
                args.orcamento, args.max)
    print("")
    print("Critério: pega primeiro os destinos com maior ratio benefício/custo,")
    print("aceitando cada um se ainda cabe no combustível restante e no")
    print("limite de missões. Detalhes e limitações: ver README.")
    if args.top:
        _banner("Ranking de candidatos por ratio (top {0})".format(args.top))
        headers = ["#", "id", "nome", "tipo", "dist(UA)", "custo",
                   "benefício", "ratio"]
        rows = [[i + 1, c.body.id, _display_name(c.body), c.body.body_type,
                 "{0:.3f}".format(c.body.distance_au), "{0:.2f}".format(c.cost),
                 c.benefit, "{0:.3f}".format(c.ratio)]
                for i, c in enumerate(plan.candidates[:args.top])]
        print_table(headers, rows)


def cmd_compare(args, data, catalog):
    planner = MissionPlanner(catalog)
    candidates = planner.candidates(exclude_star=not args.incluir_estrela)
    if args.tipo:
        candidates = [c for c in candidates if c.body.body_type == args.tipo]
    if len(candidates) > 20:
        print("O conjunto tem {0} candidatos; a força bruta exige <= 20."
              .format(len(candidates)))
        print("Sugestão: restrinja com --tipo (p. ex. Planet, Comet, Moon).")
        return 1
    greedy = planner.plan_greedy(args.orcamento, args.max,
                                 exclude_star=not args.incluir_estrela,
                                 candidates=candidates)
    optimal = planner.plan_optimal(args.orcamento, args.max,
                                   exclude_star=not args.incluir_estrela,
                                   candidates=candidates)
    print("")
    print("Candidatos considerados: {0} | orçamento: {1} | missões máx: {2}"
          .format(len(candidates), args.orcamento, args.max))
    _print_plan(greedy, "Solução GULOSA", args.orcamento, args.max)
    _print_plan(optimal, "Solução ÓPTIMA (força bruta)", args.orcamento,
                 args.max)
    gap = optimal.total_benefit - greedy.total_benefit
    print("")
    if gap > 0:
        print("A solução gulosa perde {0} pontos de benefício frente ao "
              "óptimo global (limitação da estratégia).".format(gap))
    else:
        print("Neste cenário a solução gulosa coincide com o óptimo.")


def cmd_optimize(args, data, catalog):
    """Otimização por programação dinâmica (knapsack 0/1)."""
    import time
    planner = MissionPlanner(catalog)
    print("")
    print("Restrições: combustível <= {0} | missões <= {1}"
          .format(args.orcamento, args.max))
    if args.um_por_anfitriao:
        print("Extra: no máximo uma lua por planeta anfitrião (PD por grupos).")
    print("Granularidade: {0} unidade(s) de combustível".format(args.granularidade))

    t0 = time.time()
    dp = planner.plan_dp(args.orcamento, args.max,
                         exclude_star=not args.incluir_estrela,
                         granularity=args.granularidade,
                         one_per_host=args.um_por_anfitriao)
    elapsed = time.time() - t0
    _print_plan(dp, "Plano ÓPTIMO (programação dinâmica)",
                args.orcamento, args.max)
    print("Tempo da PD: {0:.2f} s".format(elapsed))

    greedy = planner.plan_greedy(args.orcamento, args.max,
                                 exclude_star=not args.incluir_estrela)
    _print_plan(greedy, "Plano GULOSO (para comparação)",
                args.orcamento, args.max)
    gap = dp.total_benefit - greedy.total_benefit
    print("")
    print("Melhoria da PD sobre o guloso: {0} pontos de benefício."
          .format(gap))
    if args.conferir:
        # verificação de consistência: PD == força bruta num subconjunto
        # tratável (8 planetas), para atestar a correção da PD; no
        # catálogo inteiro (552 candidatos) a força bruta é inviável —
        # é justamente o caso em que a PD se justifica
        planets = [c for c in planner.candidates()
                   if c.body.body_type == "Planet"]
        dp_planets = planner.plan_dp(
            args.orcamento, args.max, candidates=planets,
            granularity=args.granularidade,
            one_per_host=args.um_por_anfitriao)
        brute = planner.plan_optimal(
            args.orcamento, args.max, candidates=planets)
        match = abs(dp_planets.total_benefit
                    - brute.total_benefit) < 1e-9
        print("Consistência (8 planetas): PD={0} | força bruta={1} — {2}"
              .format(dp_planets.total_benefit, brute.total_benefit,
                      "confere" if match else "NÃO confere"))
        print("No catálogo inteiro ({0} candidatos) a força bruta é "
              "inviável (2^{0} combinações) — por isso a PD importa."
              .format(len(planner.candidates())))


# ----------------------------------------------------- comandos da rede

def _resolve_or_error(catalog, identifier, what):
    body = catalog.locate(identifier)
    if body is None:
        raise ValueError("Não há corpo com id/nome '{0}' ({1})."
                         .format(identifier, what))
    return body


def cmd_route(args, data, catalog):
    network = ExplorationNetwork(catalog)
    try:
        origin = _resolve_or_error(catalog, args.origem, "origem")
        destination = _resolve_or_error(catalog, args.destino, "destino")
    except ValueError as exc:
        print(exc)
        return 1
    if network.resolve(origin.id) is None:
        print("'{0}' não faz parte da rede (sem órbita conhecida)."
              .format(_display_name(origin)))
        return 1
    if network.resolve(destination.id) is None:
        print("'{0}' não faz parte da rede (sem órbita conhecida)."
              .format(_display_name(destination)))
        return 1
    avoid = []
    for name in args.evitar or []:
        body = _resolve_or_error(catalog, name, "evitar")
        index = network.resolve(body.id)
        if index is not None:
            avoid.append(index)
    result = network.shortest_path(network.resolve(origin.id),
                                    network.resolve(destination.id),
                                    avoid=avoid)
    _banner("Percurso de menor custo (Dijkstra)")
    if result is None:
        print("Não existe percurso viável entre '{0}' e '{1}' "
              "(ou a zona interdita cortou o caminho)."
              .format(_display_name(origin), _display_name(destination)))
        return
    path, cost = result
    rows = [["{0} → {1}".format(_display_name(path[i - 1]),
                                 _display_name(path[i])),
             "{0:.3f}".format(network.distance_au(network.resolve(path[i].id))
               - network.distance_au(network.resolve(path[i - 1].id)))]
            for i in range(1, len(path))]
    print("Rota: " + " -> ".join(_display_name(b) for b in path))
    print("Saltos: {0}".format(len(path) - 1))
    if rows:
        print_table(["trecho", "Δ distância (UA)"], rows)
    print("Custo total de combustível: {0:.3f}".format(cost))


def cmd_sequence(args, data, catalog):
    planner = MissionPlanner(catalog)
    plan = planner.plan_greedy(args.orcamento, args.max,
                               exclude_star=not args.incluir_estrela)
    activities, dependencies = ActivityNetwork.build_from_plan(plan)
    _banner("Organização de atividades (ordenação topológica)")
    print("Plano de partida (guloso, B={0}, máx={1}): {2} destinos"
          .format(args.orcamento, args.max, len(plan.selected)))
    if args.deps:
        for dep in args.deps:
            parts = dep.split(">")
            if len(parts) != 2 or not parts[0] or not parts[1]:
                print("Dependência inválida '{0}' (use antes>depois)."
                      .format(dep))
                return 1
            dependencies.append((parts[0], parts[1]))
    try:
        order, blocked = ActivityNetwork.topological_order(
            activities, dependencies)
    except ValueError as exc:
        print(exc)
        return 1
    if blocked is None:
        print("")
        print("Sequência válida ({0} atividades):".format(len(order)))
        for step, (activity_id, label) in enumerate(order, start=1):
            print("  {0:>2}. {1} — {2}".format(step, activity_id, label))
    else:
        print("")
        print("Não existe sequência válida — dependências incompatíveis.")
        print("Atividades bloqueadas (ciclo): {0}"
              .format(", ".join(blocked)))


def cmd_connect(args, data, catalog):
    network = ExplorationNetwork(catalog)
    if args.todos:
        subset = None
        label = "rede inteira"
    else:
        bodies = catalog.list_planets()
        bodies.append(catalog.locate("soleil"))
        subset = [network.resolve(b.id) for b in bodies]
        label = "Sol + planetas ({0} corpos)".format(len(subset))
    edges, total, nodes = network.minimum_spanning_tree(subset)
    _banner("Infraestrutura de conexões (árvore geradora mínima, Kruskal)")
    print("Subconjunto: {0}".format(label))
    if not edges:
        print("Sem conexões a fazer (1 corpo só).")
        return
    rows = [["{0} → {1}".format(_display_name(u), _display_name(v)),
             "{0:.3f}".format(weight)]
            for u, v, weight in edges]
    print_table(["ligação", "custo"], rows)
    print("")
    print("Ligações selecionadas: {0} | custo total: {1:.3f}"
          .format(len(edges), total))


def cmd_transfer(args, data, catalog):
    network = ExplorationNetwork(catalog)
    try:
        origin = _resolve_or_error(catalog, args.origem, "origem")
        destination = _resolve_or_error(catalog, args.destino, "destino")
    except ValueError as exc:
        print(exc)
        return 1
    if network.resolve(origin.id) is None or \
            network.resolve(destination.id) is None:
        print("Um dos corpos não faz parte da rede (sem órbita conhecida).")
        return 1
    value, used = network.max_flow(network.resolve(origin.id),
                                    network.resolve(destination.id))
    _banner("Transferência de recursos (fluxo máximo, Edmonds-Karp)")
    print("De {0} para {1}".format(_display_name(origin),
                                    _display_name(destination)))
    if not used:
        if origin.id == destination.id:
            print("Origem e destino coincidem — fluxo 0 (nada a transferir).")
        else:
            print("Sem caminho com capacidade entre os corpos.")
        return
    rows = [["{0} → {1}".format(_display_name(u), _display_name(v)), flow]
            for u, v, flow in used]
    print_table(["ligação", "fluxo (t)"], rows)
    print("")
    print("Fluxo máximo total: {0} t".format(value))


def cmd_analyze(args, data, catalog):
    network = ExplorationNetwork(catalog)
    report = network.analysis()
    _banner("Análise das relações da rede de exploração")
    for name, value in report:
        if name == "pontos de articulação":
            print("  {0}: {1}".format(
                name, ", ".join(_display_name(b) for b in value)
                or "nenhum"))
        elif name == "maiores hubs":
            print("  maiores hubs por número de conexões:")
            for body, degree in value:
                print("    - {0}: {1}".format(_display_name(body), degree))
        else:
            print("  {0}: {1}".format(name, value))
    print("")
    print("Interpretação para o planejamento:")
    print("  - pontos de articulação são gargalos (se um cai, isola zonas);")
    print("  - ciclos independentes são rotas redundantes (segurança);")
    print("  - hubs são candidatos naturais a bases de apoio.")


# ----------------------------------------------------- minimax (duelo)

def cmd_duel(args, data, catalog):
    try:
        body_a = _resolve_or_error(catalog, args.nave_a, "nave A")
        body_b = _resolve_or_error(catalog, args.nave_b, "nave B")
    except ValueError as exc:
        print(exc)
        return 1
    ship_a = Ship.from_body(body_a)
    ship_b = Ship.from_body(body_b)
    _banner("Disputa orbital (Minimax com poda alfa-beta)")
    print("Nave A ({0}): casco {1} | ataque {2} | energia máx. {3}"
          .format(ship_a.name, ship_a.hull, ship_a.attack, ship_a.energy_max))
    print("Nave B ({0}): casco {1} | ataque {2} | energia máx. {3}"
          .format(ship_b.name, ship_b.hull, ship_b.attack, ship_b.energy_max))
    print("")
    events, result = simulate(ship_a, ship_b, args.profundidade)
    for ply, mover, action, value, state in events:
        print("  turno {0:>2} | {1:<6} joga {2:<10} | valor minimax {3:>6}"
              .format(ply, mover[:6], action, "{0:.0f}".format(value)))
    winner, hull_a, hull_b = result
    print("")
    if winner == "A":
        print("Resultado: NAVE A ({0}) venceu | casco final A={1}, B={2}"
              .format(ship_a.name, hull_a, hull_b))
    elif winner == "B":
        print("Resultado: NAVE B ({0}) venceu | casco final A={1}, B={2}"
              .format(ship_b.name, hull_a, hull_b))
    else:
        print("Resultado: empate por exaustão (limite de {0} turnos) | "
              "casco A={1}, B={2}".format(MAX_PLIES, hull_a, hull_b))


def cmd_observatory(args, data, catalog):
    _banner("Observatório virtual: posições aparentes")
    observatory = Observatory(data)
    positions = observatory.observe(args.lat, args.lon, args.elev,
                                    args.fecha, args.zona)
    headers = ["corpo", "asc. reta", "declinação", "azimut", "altura",
               "estado"]
    rows = [[position.name, position.right_ascension, position.declination,
             position.azimuth, position.altitude,
             "visível" if position.visible else "abaixo do horizonte"]
            for position in positions]
    print_table(headers, rows)
    visible = observatory.visible_positions(positions)
    print("")
    print("Corpos visíveis a partir de ({0}, {1}): {2} de {3}"
          .format(args.lat, args.lon, len(visible), len(positions)))
    highest = observatory.highest_position(positions)
    if highest:
        print("Corpo mais alto sobre o horizonte: {0} (altura {1})"
              .format(highest.name, highest.altitude))


# ------------------------------------------------- ajuda de uso

USAGE = """\
Crônicas do Espaço — use um subcomando:

  python main.py info                              resumo do universo
  python main.py localizar <id|nome>               ficha de um corpo
  python main.py buscar <texto>                    busca por nome (substring)
  python main.py prefixo <texto>                   busca por PREFIXO (Trie)
  python main.py listar [filtros]                  lista por critérios
  python main.py plan [--orcamento N --max M]      plano guloso
  python main.py comparar [--tipo T]               guloso vs. ótimo (força bruta)
  python main.py otimizar [--orcamento N --max M]  ótimo via programação dinâmica
  python main.py rota <origem> <destino> [--evitar ...]   menor custo (Dijkstra)
  python main.py sequenciar [--deps a>b,...]       ordem de atividades (topo)
  python main.py conectar [--todos]                infraestrutura mínima (Kruskal)
  python main.py transferir <origem> <destino>     fluxo máximo (Edmonds-Karp)
  python main.py analisar                          componentes, ciclos e hubs
  python main.py duelo <naveA> <naveB>             disputa (Minimax)
  python main.py observatorio                      posições no céu

Todos aceitam --offline para usar o snapshot local. Ajuda: python main.py -h
"""


# ---------------------------------------------------- configuração da linha de comandos

def build_parser():
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Crônicas do Espaço: universo temático com a API "
                    "Solar System openData (Partes 1 e 2).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=USAGE,
    )
    parser.add_argument("--offline", action="store_true",
                        help="usar o snapshot local (data/snapshot.json) em "
                             "vez de consultar a API")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("info", help="resumo do universo e métricas")

    p_locate = subparsers.add_parser("localizar",
                                     help="localizar um corpo por id ou nome")
    p_locate.add_argument("id")

    p_search = subparsers.add_parser("buscar",
                                     help="buscar por texto nos nomes")
    p_search.add_argument("texto")

    p_prefix = subparsers.add_parser("prefixo",
                                     help="buscar por PREFIXO do nome (Trie)")
    p_prefix.add_argument("texto")

    p_list = subparsers.add_parser("listar", help="listados por critérios")
    p_list.add_argument("--tipo", help="tipo de corpo (Planet, Moon, ...)")
    p_list.add_argument("--anfitriao", help="id do planeta anfitrião")
    p_list.add_argument("--gravidade-min", type=float)
    p_list.add_argument("--gravidade-max", type=float)
    p_list.add_argument("--raio-min", type=float, help="raio médio mínimo (km)")
    p_list.add_argument("--raio-max", type=float)
    p_list.add_argument("--temp-k-min", type=float, dest="temp_k_min",
                        help="temperatura mínima (kelvin)")
    p_list.add_argument("--temp-k-max", type=float, dest="temp_k_max")
    p_list.add_argument("--massa-min", type=float, dest="massa_min")
    p_list.add_argument("--massa-max", type=float, dest="massa_max")
    p_list.add_argument("--descobridor", help="texto do descobridor")
    p_list.add_argument("--descoberto", action="store_true",
                        help="só corpos com descobridor e data")

    p_plan = subparsers.add_parser("plan", help="plano de missões (guloso)")
    p_plan.add_argument("--orcamento", type=float, default=100.0,
                        help="combustível disponível (por padrão 100)")
    p_plan.add_argument("--max", type=int, default=4,
                        help="número máximo de missões (por padrão 4)")
    p_plan.add_argument("--incluir-estrela", action="store_true",
                        help="incluir o Sol como candidato")
    p_plan.add_argument("--top", type=int, default=15,
                        help="quantos candidatos mostrar no ranking")

    p_compare = subparsers.add_parser(
        "comparar", help="guloso vs. ótimo (força bruta, <= 20 candidatos)")
    p_compare.add_argument("--orcamento", type=float, default=100.0)
    p_compare.add_argument("--max", type=int, default=4)
    p_compare.add_argument("--tipo", help="restringir candidatos por tipo")
    p_compare.add_argument("--incluir-estrela", action="store_true")

    p_opt = subparsers.add_parser("otimizar",
                                   help="ótimo via programação dinâmica")
    p_opt.add_argument("--orcamento", type=float, default=100.0,
                       help="combustível disponível (por padrão 100)")
    p_opt.add_argument("--max", type=int, default=4,
                       help="número máximo de missões (por padrão 4)")
    p_opt.add_argument("--granularidade", type=float, default=0.1,
                       help="unidade de discretização do combustível")
    p_opt.add_argument("--um-por-anfitriao", dest="um_por_anfitriao",
                       action="store_true",
                       help="no máximo uma lua por planeta anfitrião")
    p_opt.add_argument("--conferir", action="store_true",
                       help="comparar com a força bruta (<= 20 candidatos)")
    p_opt.add_argument("--incluir-estrela", action="store_true")

    p_route = subparsers.add_parser("rota",
                                    help="percurso de menor custo (Dijkstra)")
    p_route.add_argument("origem")
    p_route.add_argument("destino")
    p_route.add_argument("--evitar", nargs="*", default=[],
                         help="corpos a evitar (zonas interditas)")

    p_seq = subparsers.add_parser("sequenciar",
                                  help="sequência de atividades (topológica)")
    p_seq.add_argument("--orcamento", type=float, default=100.0)
    p_seq.add_argument("--max", type=int, default=4)
    p_seq.add_argument("--deps", nargs="*", default=[],
                       help="dependências extras, antes>depois ...")
    p_seq.add_argument("--incluir-estrela", action="store_true")

    p_conn = subparsers.add_parser("conectar",
                                   help="infraestrutura mínima (Kruskal)")
    p_conn.add_argument("--todos", action="store_true",
                         help="usar a rede inteira (não só Sol + planetas)")
    p_conn.add_argument("--incluir-estrela", action="store_true")

    p_flow = subparsers.add_parser("transferir",
                                   help="fluxo máximo (Edmonds-Karp)")
    p_flow.add_argument("origem")
    p_flow.add_argument("destino")

    subparsers.add_parser("analisar",
                          help="componentes, ciclos e hubs da rede")

    p_duel = subparsers.add_parser("duelo",
                                   help="disputa entre naves (Minimax)")
    p_duel.add_argument("nave_a")
    p_duel.add_argument("nave_b")
    p_duel.add_argument("--profundidade", type=int, default=8,
                        help="profundidade da busca Minimax (padrão 8)")

    p_obs = subparsers.add_parser("observatorio",
                                  help="posições dos corpos no céu")
    p_obs.add_argument("--lat", type=float, default=-31.7719)
    p_obs.add_argument("--lon", type=float, default=-52.3426)
    p_obs.add_argument("--elev", type=int, default=7)
    p_obs.add_argument("--fecha", default=None,
                       help="instante UTC ISO 8601 (yyyy-MM-ddThh:mm:ss)")
    p_obs.add_argument("--zona", type=int, default=-3, help="zona horária")

    return parser


COMMANDS = {
    "info": cmd_info,
    "localizar": cmd_locate,
    "buscar": cmd_search,
    "prefixo": cmd_prefix,
    "listar": cmd_list,
    "plan": cmd_plan,
    "comparar": cmd_compare,
    "otimizar": cmd_optimize,
    "rota": cmd_route,
    "sequenciar": cmd_sequence,
    "conectar": cmd_connect,
    "transferir": cmd_transfer,
    "analisar": cmd_analyze,
    "duelo": cmd_duel,
    "observatorio": cmd_observatory,
}


def main(argv=None):
    _configure_console()
    parser = build_parser()
    args = parser.parse_args(argv)
    data, catalog = _load_catalog(offline=args.offline)

    if args.command is None:
        print(USAGE)
        return 0
    handler = COMMANDS.get(args.command, None)
    if handler is None:
        parser.print_help()
        return 1
    return handler(args, data, catalog) or 0


if __name__ == "__main__":
    sys.exit(main())