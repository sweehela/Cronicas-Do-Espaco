"""Opção D: tomada de decisão em cenários competitivos (Minimax).

O cenário: um DISPUTA ORBITAL entre duas naves, cada uma construída a
partir de um corpo celeste do catálogo. Duas agências rivais disputam
o mesmo ponto estratégico; cada uma comanda uma nave e as duas jogam
perfeitamente informadas, alternando turnos — um jogo soma-zero com
informação completa, exatamente o terreno do Minimax.

Modelagem:
  - cada nave herda atributos DO CORPO (dados da API), em escala
    logarítmica para o Sol não destruir todo mundo de um golpe:
      * casco (HP)   = 40 + 20 x ln(1 + gravidade)
      * ataque       = 6 + 2 x ln(1 + vel. escape / 1000)
      * energia máx. = 12 + 2 x ln(1 + vel. escape / 1000)
  - ações por turno (determinísticas, as duas jogam o mesmo jogo):
      * DISPARAR   (5 de energia): dano = ataque − escudo do alvo
        (mínimo 1); o escudo do alvo é consumido;
      * ESCUDAR    (3 de energia): levanta escudo 5, que vale até o
        próximo ataque sofrido ou até a próxima ação própria;
      * RECARREGAR (grátis): +8 de energia (até o máximo).
  - estado: (casco A, casco B, energia A, energia B, escudo A,
    escudo B, vez de quem) — nada escondido, sem aleatoriedade;
  - término: casco <= 0 (derrota de um lado) ou limite de turnos;
  - valores: vitória = +1000 + (casco próprio − casco inimigo),
    derrota = o simétrico — o desempate prefere vencer com mais
    casco (vitórias rápidas e saudáveis).

Solução: negamax (Minimax de dois jogadores) com poda alfa-beta.
Com no máximo 3 ações por turno, a árvore tem 3^d folhas na
profundidade d — a poda corta a maior parte. Complexidade:
O(3^d) no pior caso, O(sqrt(3^d)) ~ O(1,73^d) com poda em média.

Limitações: sem aleatoriedade nem informação oculta (se houvesse,
precisaria de expectiminimax); profundidade limitada (o horizonte é
aproximado por uma heurística); sem ações simultâneas. Serve para
qualquer duelo 1 contra 1 com esse conjunto de ações.

Restrição do trabalho: não usa o tipo dict do Python.
"""

import math
from dataclasses import dataclass

COST_FIRE = 5
COST_SHIELD = 3
RECHARGE = 8
SHIELD_VALUE = 5
WIN_BASE = 1000
MAX_PLIES = 200

ACTION_FIRE = "disparar"
ACTION_SHIELD = "escudar"
ACTION_RECHARGE = "recarregar"


@dataclass
class Ship:
    """Nave derivada de um corpo celeste."""

    body: object
    hull: int
    attack: int
    energy_max: int

    @classmethod
    def from_body(cls, body):
        gravity = body.gravity or 0.0
        escape = body.escape_velocity or 0.0
        return cls(
            body=body,
            hull=40 + int(20.0 * math.log1p(gravity)),
            attack=6 + int(2.0 * math.log1p(escape / 1000.0)),
            energy_max=12 + int(2.0 * math.log1p(escape / 1000.0)),
        )

    @property
    def name(self):
        return self.body.english_name or self.body.name


def initial_state(ship_a, ship_b):
    """Estado inicial: cascos cheios, energia pela metade, vez da nave A."""
    return (ship_a.hull, ship_b.hull,
            ship_a.energy_max // 2, ship_b.energy_max // 2,
            0, 0, 0)


def available_actions(state):
    """Ações possíveis para quem joga neste estado."""
    _h0, _h1, energy0, energy1, _s0, _s1, turn = state
    energy = energy0 if turn == 0 else energy1
    actions = []
    if energy >= COST_FIRE:
        actions.append(ACTION_FIRE)
    if energy >= COST_SHIELD:
        actions.append(ACTION_SHIELD)
    actions.append(ACTION_RECHARGE)
    return actions


def apply_action(state, action, ships):
    """Estado seguinte depois da ação de quem está jogando."""
    hull0, hull1, energy0, energy1, shield0, shield1, turn = state
    if turn == 0:
        own, foe = ships[0], ships[1]
        hull_o, hull_f, energy_o, shield_o, shield_f = (
            hull0, hull1, energy0, shield0, shield1)
    else:
        own, foe = ships[1], ships[0]
        hull_o, hull_f, energy_o, shield_o, shield_f = (
            hull1, hull0, energy1, shield1, shield0)

    if action == ACTION_FIRE:
        energy_o -= COST_FIRE
        damage = max(1, own.attack - shield_f)
        hull_f -= damage
        shield_f = 0
    elif action == ACTION_SHIELD:
        energy_o -= COST_SHIELD
        shield_o = SHIELD_VALUE
    else:
        energy_o = min(own.energy_max, energy_o + RECHARGE)

    if turn == 0:
        return (hull_o, hull_f, energy_o, energy1, shield_o, shield_f, 1)
    return (hull_f, hull_o, energy0, energy_o, shield_f, shield_o, 0)


def _perspective(state):
    """Separa o estado do ponto de vista de quem joga."""
    hull0, hull1, energy0, energy1, shield0, shield1, turn = state
    if turn == 0:
        return (hull0, energy0, shield0, hull1, energy1, shield1)
    return (hull1, energy1, shield1, hull0, energy0, shield0)


def _terminal_value(state):
    """Valor se o estado já é final, do ponto de vista de quem joga."""
    hull0, hull1, _e0, _e1, _s0, _s1, turn = state
    own, foe = (hull0, hull1) if turn == 0 else (hull1, hull0)
    if foe <= 0 and own <= 0:
        return 0
    if foe <= 0:
        return WIN_BASE + own - foe
    if own <= 0:
        return -(WIN_BASE + foe - own)
    return None


def _heuristic(state):
    """Avaliação do estado no horizonte da busca (vez de quem joga)."""
    hull_o, energy_o, shield_o, hull_f, energy_f, shield_f = \
        _perspective(state)
    return ((hull_o - hull_f)
            + 0.25 * (energy_o - energy_f)
            + 0.5 * (shield_o - shield_f))


def search(state, ships, depth, alpha, beta):
    """Negamax com poda alfa-beta: valor do estado para quem joga."""
    terminal = _terminal_value(state)
    if terminal is not None:
        return terminal
    if depth <= 0:
        return _heuristic(state)
    best = None
    for action in available_actions(state):
        value = -search(apply_action(state, action, ships), ships,
                        depth - 1, -beta, -alpha)
        if best is None or value > best:
            best = value
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break  # poda: o adversário nunca deixaria chegar aqui
    return best


def best_action(state, ships, depth):
    """Melhor ação para quem joga, com o valor esperado do estado."""
    best = None
    alpha, beta = -float("inf"), float("inf")
    for action in available_actions(state):
        value = -search(apply_action(state, action, ships), ships,
                        depth - 1, -beta, -alpha)
        if best is None or value > best[1]:
            best = (action, value)
        if best[1] > alpha:
            alpha = best[1]
    return best


def simulate(ship_a, ship_b, depth):
    """Disputa completa: as duas jogam minimax a cada turno.

    Devolve (eventos, resultado): eventos é uma lista de
    (nº do turno, nave, ação, valor minimax, estado depois) e o
    resultado é ("A"/"B"/"empate", casco A final, casco B final).
    """
    state = initial_state(ship_a, ship_b)
    ships = (ship_a, ship_b)
    events = []
    for ply in range(1, MAX_PLIES + 1):
        terminal = _terminal_value(state)
        if terminal is not None:
            break
        mover = ships[state[6]]
        action, value = best_action(state, ships, depth)
        state = apply_action(state, action, ships)
        events.append((ply, mover.name, action, value, state))
    hull_a, hull_b = state[0], state[1]
    if hull_a <= 0 and hull_b <= 0:
        winner = "empate"
    elif hull_b <= 0:
        winner = "A"
    elif hull_a <= 0:
        winner = "B"
    else:
        winner = "empate"
    return (events, (winner, hull_a, hull_b))
