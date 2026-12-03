# Crônicas do Espaço

Sistema em **Python** que usa a API *Solar System openData* para montar um
catálogo do Sistema Solar com os 554 corpos celestes (planetas, luas,
asteroides, cometas, planetas anões e o Sol). Permite localizar corpos por
nome, buscar por prefixo, listar por filtros, ver onde eles estão no céu,
planejar missões com estratégia gulosa **e com programação dinâmica**, e
planejar rotas, conexões e disputas sobre uma rede de exploração.

Trabalho prático de Estruturas de Dados Avançadas — Partes 1 e 2.

---

## 1. Fonte de dados

| Dado | Valor |
| --- | --- |
| **API** | Solar System openData (v3.0.1) |
| **Endereço** | `https://api.le-systeme-solaire.net/rest` |
| **Documentação** | `https://api.le-systeme-solaire.net/rest/` (OpenAPI 3.1) |
| **Autenticação** | Cabeçalho `Authorization: Bearer <chave>` |
| **Chave pessoal** | guardada em `secrets.py` (não vai para o git; ver sessão 8) |
| **Data da consulta** | 23/09/2026 |

Escolhi essa API porque ela tem dados reais dos 554 corpos do
Sistema Solar, com atributos físicos e orbitais que permitem localizar corpos
por nome, buscar por prefixo e por características, listar por critérios e
montar problemas de seleção de missões (com custo e benefício) **e** problemas
de redes (rotas, conexões e fluxos) sobre o Sistema Solar.

### 1.1 Endpoints usados

| Endpoint | O que faz | Onde é usado |
| --- | --- | --- |
| `GET /bodies` | Lista todos os corpos celestes | Carrega o catálogo no início |
| `GET /bodies/{id}` | Mostra um corpo específico | Comando `localizar` (online) |
| `GET /knowncount` | Contagens oficiais de objetos conhecidos | Comando `info` |
| `GET /positions` | Posição dos corpos no céu a partir de um lugar | Comando `observatorio` |

### 1.2 Exemplos de requisição

Nos exemplos, `$API_KEY` é a chave pessoal (que fica em `secrets.py`).

```bash
# Lista todos os corpos
curl -H "Authorization: Bearer $API_KEY" \
     "https://api.le-systeme-solaire.net/rest/bodies/"

# Só asteroides, com alguns campos e ordenados
curl -H "Authorization: Bearer $API_KEY" \
  "https://api.le-systeme-solaire.net/rest/bodies?filter[]=bodyType,eq,Asteroid&data=id,name,semimajorAxis,gravity&order=id,asc&page=1,5"

# Um corpo específico
curl -H "Authorization: Bearer $API_KEY" \
     "https://api.le-systeme-solaire.net/rest/bodies/terre"

# Posições visíveis a partir de Pelotas/RS
curl -H "Authorization: Bearer $API_KEY" \
  "https://api.le-systeme-solaire.net/rest/positions?lat=-31.7719&lon=-52.3426&elev=7&datetime=2026-09-23T00:00:00&zone=-3"
```

Exemplo de resposta (fragmento):

```json
{"bodies":[{"id":"2006sq372","name":"(308933) 2006 SQ372","semimajorAxis":151692240180,"gravity":0.0},
            {"id":"9-metis","name":"(9) M\u01d0tis","semimajorAxis":357052000,"gravity":0.0}]}
```

### 1.3 Estrutura dos dados

`GET /bodies` devolve um objeto com uma lista `bodies`. Cada corpo tem essa
forma:

```json
{
  "id": "uranus",
  "name": "Uranus",
  "englishName": "Uranus",
  "isPlanet": true,
  "moons": [{"moon": "Ariel", "rel": "https://.../bodies/ariel"}, ...],
  "semimajorAxis": 2870658186,
  "density": 1.27,
  "gravity": 8.87,
  "escape": 21380.0,
  "meanRadius": 25362.0,
  "sideralOrbit": 30685.4,
  "aroundPlanet": null,
  "discoveredBy": "William Herschel",
  "discoveryDate": "13/03/1781",
  "avgTemp": 76,
  "bodyType": "Planet",
  "rel": "https://api.le-systeme-solaire.net/rest/bodies/uranus"
}
```

Observações:
- `avgTemp` está em **kelvin** (0 = desconhecido). Ex: Vénus 737 K, Terra 288 K.
- `aroundPlanet` mostra o planeta anfitrião das luas (`{"planet": "terra", ...}`).
- A consulta de 23/09/2026 trouxe **554 corpos**: 8 Planet, 479 Moon,
  55 Asteroid, 7 Comet, 4 Dwarf Planet e 1 Star.

---

## 2. Arquitetura do sistema

```
cronicasDoEspaco/
├── main.py                     # Linha de comandos (Partes 1 e 2)
├── requirements.txt            # Sem dependências externas (só stdlib)
├── data/snapshot.json          # Resposta da API guardada (offline; fora do git)
├── solar_system/
│   ├── config.py               # Config: URL, chave, caminhos
│   ├── api_client.py           # Cliente HTTP e leitura de JSON (sem dict)
│   ├── json_object.py          # Objeto JSON como lista de pares
│   ├── models.py               # Modelos: Body, Position, KnownCount
│   ├── data_acquisition.py     # Pega os dados da API e organiza
│   ├── catalog.py              # Catálogo: índices Hash + Trie + Árvore B
│   ├── observatory.py          # Observatório virtual (funcionalidade extra)
│   ├── mission_planner.py       # Guloso + força bruta + ★ PD (knapsack 0/1)
│   ├── exploration_network.py  # ★ Rede: Dijkstra, Kruskal, Edmonds-Karp, Kahn
│   ├── fleet_combat.py         # ★ Opção D: duelo de naves (Minimax + alfa-beta)
│   └── structures/
│       ├── instrumented.py     # Base para medir métricas por dentro
│       ├── hash_table.py       # ★ Tabela Hash (Parte 1)
│       ├── trie.py             # ★ Trie (Parte 2)
│       ├── btree.py            # ★ Árvore B (Parte 2)
│       ├── trie_interface.py   # Interface da Trie
│       └── btree_interface.py  # Interface da Árvore B
└── tests/                      # Testes (81 casos, sem internet)
```

**Restrição cumprida:** em todo o código-fonte é proibido usar o tipo `dict`
do Python. Os documentos JSON são lidos com `json.loads(text,
object_pairs_hook=...)`, que entrega cada objeto como uma lista de pares
(chave, valor) guardada na classe `JsonObject` (`solar_system/json_object.py`).
Todas as agregações internas usam as estruturas que implementei (Tabela Hash,
Trie e Árvore B) ou listas de pares.

### 2.1 Mudanças desde a Parte 1

- **Estruturas:** implementei a **Trie** e a **Árvore B** que na Parte 1
  estavam só como interfaces. As interfaces foram mantidas (só ajustei a
  semântica de `search`/`delete` da Árvore B para devolver **listas** de
  valores por chave — justificativa na seção 5.3, porque vários corpos
  compartilham o mesmo valor numérico).
- **Catálogo:** ganhou dois índices a mais — a **Trie** dos nomes (busca por
  prefixo) e uma **Árvore B por atributo numérico** (raio, gravidade,
  temperatura) para consultas por faixa em ordem.
- **Planejamento:** além do guloso, agora há **programação dinâmica**
  (knapsack 0/1 com 2 ou 3 restrições) que acha a solução **ótima**.
- **Redes:** módulo novo (`exploration_network.py`) com Dijkstra, Kruskal,
  Edmonds-Karp, ordenação topológica (Kahn) e análise de conectividade.
- **Funcionalidade extra:** Opção D — **disputa entre naves** com Minimax
  e poda alfa-beta (`fleet_combat.py`).
- **Menu interativo:** removido. O sistema agora roda só por linha de
  comandos (`python main.py <comando>`); sem subcomando, mostra a ajuda.

---

## 3. Módulo de aquisição de dados

`solar_system/data_acquisition.py` — classe `SolarSystemData`. O que faz:

1. **Faz as requisições HTTP**: `api_client.get_json()` faz `GET` com o
   cabeçalho `Authorization: Bearer <chave>`, timeout de 30 s e 2 tentativas
   se a rede falhar.
2. **Lê e interpreta as respostas**: converte o JSON sem usar `dict`
   (JsonObject + listas).
3. **Filtra os campos importantes**: `_map_body()` pega os ~30 campos
   relevantes de cada corpo e descarta o resto.
4. **Transforma nos modelos internos**: cada corpo vira um objeto `Body`
   que depois carrega o catálogo.

**Modalidade principal: Nível 1 — Consumo Dinâmico.** O programa consulta a
API em tempo real. Se a API não estiver acessível (sem chave, sem rede), o
sistema cai sozinho no snapshot local (`data/snapshot.json`) e avisa — assim
todos os comandos funcionam mesmo sem internet.

**Backup Nível 2 (Consumo Estático).** Cada resposta com sucesso é guardada
crua em `data/snapshot.json`. A flag `--offline` força o uso desse arquivo
(útil para demonstrações e testes).

---

## 4. Estrutura: Tabela Hash (Parte 1)

### 4.1 Por que escolhi a Tabela Hash

Das três estruturas previstas, implementei a Tabela Hash por completo na
Parte 1. Justificativa:

| O que o sistema mais precisa fazer | Qual estrutura resolve melhor |
| --- | --- |
| Achar um corpo por **id** | Tabela Hash: **O(1)** em média |
| Buscar por nome exato | Tabela Hash: **O(1)** em média |
| Buscar por **prefixo** do nome ("mar", "titan"...) | Trie → **seção 5** |
| Listar por **intervalos** numéricos (raio, gravidade) | Árvore B → **seção 5** |

### 4.2 Como funciona

Arquivo: `solar_system/structures/hash_table.py`

- **Encadeamento separado**: colisões viram listas ligadas dentro da posição.
- **Função hash**: FNV-1a de 32 bits — espalha as chaves de forma uniforme.
- **Cresce sozinha**: acima de 75% de ocupação, dobra e reorganiza.
- **Métricas medidas por dentro** (não calculadas depois):

| Métrica | Valor após carregar os 554 corpos |
| --- | --- |
| Entradas | 554 |
| Capacidade | 1024 |
| **Fator de carga** | **0,541** |
| **Colisões** | **145** |
| Cadeia mais longa | 4 |
| Redimensionamentos | 4 |

### 4.3 Integração

`catalog.py` usa duas Tabelas Hash como índices:
- `_by_id`: índice principal, pela chave `id` de cada corpo;
- `_by_name`: índice secundário pelos nomes em **português e inglês**
  (sem acentos e em minúsculas).

As buscas aceitam português e inglês, normalizados. Os nomes em português
dos corpos principais estão numa lista `_PORTUGUESE_NAMES` em `catalog.py`
(Plutão→pluton, Saturno→saturne, Úrano→uranus, Lua→lune, Sol→soleil...).
Assim, `localizar plutao`, `Plutão` e `pluto` acham todos o corpo de id
`pluton`.

### 4.4 Análise de complexidade

Seja *n* o número de entradas, *m* a capacidade e α = n/m o fator de carga.
Com encadeamento separado e FNV-1a, as listas têm tamanho médio α:

| Operação | Pior caso | Caso médio |
| --- | --- | --- |
| `insert` (sem redimensionar) | O(α) | O(1) quando α ≤ 0,75 |
| `insert` (com redimensionar) | O(n) | **O(1) amortizado** |
| `get` / `contains` | O(α) | O(1) |
| `delete` | O(α) | O(1) |
| `keys` / `values` / `items` | O(n + m) | O(n + m) |

### 4.5 Análise amortizada do redimensionamento

O redimensionamento custa O(n) mas só uma a cada Θ(n) inserções, então o
custo **por operação** se mantém O(1) amortizado.

Traço real (duas tabelas, 4 redimensionamentos cada, capacidade inicial 64):

| Redim. | Capacidade | Entradas realocadas |
| --- | --- | --- |
| 1.º | 64 → 128 | 48 |
| 2.º | 128 → 256 | 96 |
| 3.º | 256 → 512 | 192 |
| 4.º | 512 → 1024 | 384 |

Custo total = 554 inserções + 1440 realocações (4 redim. × 2 tabelas) =
**1994** operações. Custo amortizado por inserção = 1994 / 554 ≈ **3,60**
— claramente constante.

**Método do potencial.** Φ(T) = 2·n − m (≥ 0 logo após redimensionar).
Custo amortizado de uma inserção sem redimensionar: 1 + ΔΦ = 1 + 2 = **3**
= O(1). Com redimensionamento (n = m, m dobra): ΔΦ = (2n − 2m) − (2n − m)
= −m, então custo amortizado = (n+1) − m ≤ **1** = O(1). Como Φ ≥ 0
sempre, a soma dos custos amortizados limita o custo real: **O(1)
amortizado por operação**. Para N = 554, isso dá ≈ 3,6 por inserção —
exatamente o 3,60 medido.

---

## 5. Estruturas implementadas na Parte 2: Trie e Árvore B

As duas foram implementadas respeitando as interfaces projetadas na Parte 1
(classes abstratas `abc.ABC`). As três estruturas convivem no `catalog.py`
como índices, e o resto do sistema usa só as operações públicas — nunca os
detalhes internos.

### 5.1 Trie — busca por prefixo de nome

Arquivo: `solar_system/structures/trie.py`.

**Decisões de implementação:**
- os filhos de cada nó ficam numa **Tabela Hash** (a da Parte 1) chaveada
  pelo caractere — a Trie reutiliza uma estrutura própria em vez de `dict`;
- a estrutura mede por dentro quantos **nós foram visitados** nas buscas
  (`get`, `search`, `starts_with`);
- chaves guardadas normalizadas (minúsculas, sem acentos); quem normaliza
  é o catálogo.

**Operações e complexidade** (seja *L* o tamanho da chave e *Σ* o alfabeto):

| Operação | Complexidade |
| --- | --- |
| `insert(key, value)` | O(L) |
| `get` / `search` | O(L) |
| `starts_with(prefix)` | O(L + nº de casamentos × comprimento médio) |
| `delete` | O(L) |
| `__len__` | O(1) |
| `nodes_visited()` | O(1) (métrica acumulada) |

**Integração:** o `Catalog` carrega todos os nomes (inglês, original e
português) na Trie. O comando `prefixo` (e o método `search_prefix`) devolve
os corpos cujo nome **começa** com o texto — sem varrer o catálogo inteiro.
Carregados os 554 corpos, a Trie tem **664 chaves** (cada corpo costuma ter
2–3 nomes) e visitar o prefixo "mar" percorre só alguns nós.

### 5.2 Árvore B — índices ordenados por número

Arquivo: `solar_system/structures/btree.py`.

**Decisões de implementação:**
- **grau mínimo t = 5** (cada nó tem até 2t−1 = 9 chaves); quando enche,
  divide ao meio — o contador de **splits** mede isso;
- **chaves duplicadas são permitidas**: vários corpos compartilham o mesmo
  valor numérico, então cada chave guarda uma **lista de valores**
  (adaptação da interface — `search` devolve a lista, e não um único valor);
- `range_query` percorre em **ordem**, descendo só pelos filhos cuja janela
  encosta na faixa pedida;
- métricas: **altura** e **divisões de nós (splits)**.

**Operações e complexidade** (seja *n* o número de chaves, *h* a altura,
*t* o grau mínimo):

| Operação | Complexidade |
| --- | --- |
| `insert` | O(t·h) |
| `search` | O(t·h) |
| `range_query(lo, hi)` | O(t·h + k) com *k* = nº de casamentos |
| `minimum` / `maximum` | O(h) |
| `delete` | O(t·h) |
| `height` / `splits` | O(1) (métricas) |

Como a Árvore B mantém *h* = O(log_t n), com *t* = 5 e *n* ≈ 130 (raio),
*h* ≈ 3 — confirmado pela instrumentação (altura 3, 22 splits).

**Integração:** o `Catalog` monta uma Árvore B por atributo numérico
(`radius`, `gravity`, `temp_k`) só para os corpos que têm o dado. O
`list_bodies` usa a árvore do atributo **mais seletivo** como pré-filtro
(daí a lista já sai ordenada por ele), aplicando o resto dos critérios por
cima. Resultado ao carregar o catálogo:

| Árvore B | chaves | altura | splits |
| --- | --- | --- | --- |
| raio | 130 | 3 | 22 |
| gravidade | 44 | 2 | 7 |
| temperatura | 12 | 2 | 1 |

### 5.3 Alteração justificada de interface

A interface da Parte 1 dizia `search(key)` → "o valor da chave". Na prática,
vários corpos têm o mesmo valor numérico (ex.: várias luas com gravidade
0,0, ou o mesmo raio). Mantive o nome `search`, mas ele devolve a **lista**
de valores associados à chave — mesma ideia para `range_query` e
`minimum`/`maximum`. É uma generalização natural e foi documentada; o resto
do sistema já foi escrito considerando-a. As outras operações da interface
(`insert`, `delete`, `__len__`, `height`, `splits`) ficaram iguais.

---

## 6. Otimização de missões (programação dinâmica)

### 6.1 Formulação

A agência tem **combustível limitado** (orçamento `B`) e um **número máximo
de missões** (`M`). Cada destino tem um **custo** e um **benefício**
científico. O objetivo é escolher um conjunto de destinos que *maximize o
benefício total* respeitando as duas restrições — um **knapsack 0/1 com duas
restrições**.

Há ainda uma **restrição opcional** (logística de janela de lançamento):
no máximo **uma lua por planeta anfitrião**. Aí vira knapsack **por grupos**
(multiple-choice knapsack): cada anfitrião forma um grupo, e a PD escolhe no
máximo um membro por grupo.

### 6.2 Custos e benefícios

Custo (unidades de combustível): `custo = 2 × distância_efetiva_UA + 0,35 ×
gravidade`. Benefício (pontos): base por tipo (Planeta 50, Planeta Anão 40,
Lua 30, Cometa 20, Asteroide 15, Estrela 10) + 15 se a temperatura está na
zona habitável (223–323 K) + 10 se o raio ≥ 1.000 km + 10 se a densidade
≥ 5,0. (Mesma fórmula da Parte 1, mantida.)

### 6.3 Solução por programação dinâmica

`dp[b][m]` = melhor benefício usando **exatamente** *b* unidades de
combustível e **exatamente** *m* missões (semântica "exata", que deixa a
reconstrução sem ambiguidade). Processo por grupos; guardo a tabela de
cada grupo para reconstruir a solução andando de trás para frente.

**Discretização do combustível.** Custos são contínuos, então escolho uma
granularidade `g` e arredondo cada custo **para cima** em unidades — assim a
solução da PD **nunca estoura** o orçamento real (pode, no máximo, deixar de
aproveitar frações menores que `g`). A granularidade troca precisão por
velocidade; o padrão é `0,1` e o total de unidades é limitado a 1.000
(`DP_MAX_UNITS`).

### 6.4 Análise de complexidade

Sejam *n* candidatos, *U* as unidades de combustível (≤ 1.000) e *M* as
missões:

- **tempo:** O(n · U · M);
- **espaço:** O(U · M) por camada (guardamos uma camada por grupo, mas
  cada uma tem tamanho U·M).

Para o catálogo completo (n = 552, B = 100, M = 4) com granularidade 0,1:
U = 1.000, então ≈ 552 · 1.000 · 4 ≈ 2,2 M operações → **~0,2 s** na prática.

### 6.5 Resultados e limitações

```
$ python main.py --offline otimizar --orcamento 100 --max 4 --conferir
Plano ÓPTIMO (PD): 4 missões, combustível 16.40/100, benefício 285
Plano GULOSO:     4 missões, combustível 14.62/100, benefício 265
Melhoria da PD sobre o guloso: 20 pontos.
Consistência (8 planetas): PD=285 | força bruta=285 — confere.
```

A PD acha **285** pontos (Terra, Vénus, Mercúrio, Marte); o guloso para em
265 porque ele pega a Lua (alto ratio) e deixa de fora Marte, que sozinho
vale mais. A verificação com a força bruta (8 planetas, tratável) confirma
que a PD bate com o ótimo global — e no catálogo inteiro (2^552 combinações)
a força bruta é inviável, **é por isso que a PD importa**.

**Limitações:** a discretização pode perder até `g` por item de precisão
(reduzível com granularidade menor, ao custo de mais tempo/memória); a PD é
exata para o problema modelado, mas o modelo é o 0/1 (não admite frações de
missão); a restrição "uma por anfitrião" só cobre luas (planetas anão e
asteroides sem anfitrião ficam livres).

### 6.6 O guloso da Parte 1 (mantido)

O `plan` (estratégia gulosa por ratio benefício/custo) e o `comparar`
(guloso vs. força bruta, ≤ 20 candidatos) continuam iguais. São rápidos
(O(n log n)) e servem de baseline; a PD mostra o quanto o guloso deixa na
mesa.

---

## 7. Rede de exploração e planejamento de operações

Arquivo: `solar_system/exploration_network.py`.

### 7.1 Modelagem

O Sistema Solar vira um **grafo não direcionado e ponderado**:
- **Vértices:** os corpos com órbita conhecida (semieixo maior > 0) — no
  snapshot, 553 (o Sol entra com distância 0, como raiz);
- **Arestas (rotas de transferência):**
  - **hierarquia orbital** — cada corpo ligado ao seu "pai" (luas ao planeta
    anfitrião; planetas, anões, asteroides e cometas ao Sol);
  - **rotas diretas entre planetas vizinhos em distância** (manobras curtas
    tipo Hohmann), que criam **ciclos** e rotas alternativas que não passam
    pelo Sol;
- **Peso de uma aresta (u,v):** `2 × |dist_sol(u) − dist_sol(v)|` —
  combustível da transferência de ida e volta entre as duas órbitas (a Lua
  usa a distância heliocêntrica do anfitrião somada à sua);
- **Capacidade de uma aresta:** `max(1, 30 / (1 + peso))` — rotas curtas
  sustentam mais toneladas por ciclo de transferência.

No total: **553 corpos, 559 ligações, 1 componente, 7 ciclos independentes**.

### 7.2 5.1 — Planejamento de deslocamentos (Dijkstra)

`rota <origem> <destino> [--evitar corpo ...]` — percurso de menor custo,
via **Dijkstra com heap binário** (Fibonacci não, mas com heap binário é
O((V + E) log V)). Trata origem = destino (custo 0), corpos fora da rede e
percurso inviável (quando a zona interdita isola o destino).

```
$ python main.py --offline rota lune titan
Rota: Lua -> Terra -> Marte -> Júpiter -> Saturno -> Titã
Saltos: 5 | Custo total: 17.095
```

### 7.3 5.2 — Organização de atividades (ordenação topológica, Kahn)

`sequenciar [--orcamento N --max M] [--deps antes>depois ...]` — deriva as
atividades de um plano (montar a frota → mapear → pousar → amostras por
destino → relatório final) e calcula uma **ordem válida** pelo algoritmo de
**Kahn** (indegrees + fila). Se houver **ciclo** nas dependências
(inclusive as que o usuário adiciona), avisa quais atividades ficaram
bloqueadas.

**Complexidade:** O(V + E).

### 7.4 5.3 — Planejamento de conexões (Kruskal / MST)

`conectar [--todos]` — **árvore geradora de custo mínimo** por **Kruskal**
com Union-Find (compressão de caminho + união por rank). Por padrão usa o
Sol + os 8 planetas; com `--todos`, a rede inteira.

```
$ python main.py --offline conectar
8 ligações | custo total: 60.140
```

**Complexidade:** O(E log E).

### 7.5 5.4 — Transferência de recursos (Edmonds-Karp / fluxo máximo)

`transferir <origem> <destino>` — **fluxo máximo** com **Edmonds-Karp**
(caminhos aumentantes por BFS sobre a matriz de capacidades residuais).
Mostra o fluxo total e quais ligações foram usadas.

```
$ python main.py --offline transferir lune mars
Lua→Terra 26, Terra→Sol 10, Vénus→Sol 1, Terra→Marte 15
Fluxo máximo total: 26 t
```

**Complexidade:** O(V · E²) no pior caso; na prática a rede é quase uma
árvore (E ≈ V), então os caminhos aumentantes são poucos.

### 7.6 5.5 — Análise das relações

`analisar` — componentes conexos (Union-Find), **número de ciclos
independentes** (E − V + C, número ciclomático), **pontos de articulação**
(remoção que aumenta o número de componentes — O(V·(V + E)), viável porque a
rede é leve) e **hubs** por grau.

**Como isso ajuda o planejamento:** pontos de articulação são gargalos
logísticos (se um cai, isola zonas); ciclos independentes são rotas
redundantes (segurança); hubs são candidatos naturais a bases de apoio.

```
$ python main.py --offline analisar
corpos na rede: 553 | ligações: 559 | componentes: 1 | ciclos: 7
pontos de articulação: Sol, Plutão, Júpiter, ... (corpos com luas)
maiores hubs: Saturno (299), Júpiter (118), Sol (73), ...
```

---

## 8. Opção D — Disputa entre naves (Minimax)

Arquivo: `solar_system/fleet_combat.py`.

### 8.1 O problema

Um **disputa orbital** entre duas naves rivais, cada uma construída a partir
de um corpo celeste do catálogo. Turnos alternados, informação completa,
sem aleatoriedade — um jogo soma-zero de dois jogadores, o terreno natural
do **Minimax**.

### 8.2 Decisões de modelagem

Cada nave herda atributos **do corpo** (dados da API), em escala
logarítmica para o Sol não destruir tudo de um golpe:

| Atributo da nave | Fórmula (a partir do corpo) |
| --- | --- |
| casco (HP) | `40 + 20·ln(1 + gravidade)` |
| ataque | `6 + 2·ln(1 + escape/1000)` |
| energia máxima | `12 + 2·ln(1 + escape/1000)` |

Ações por turno (determinísticas):
- **DISPARAR** (5 de energia): dano = `ataque − escudo do alvo` (mínimo 1);
  o escudo do alvo é consumido;
- **ESCUDAR** (3 de energia): levanta escudo 5, que vale até o próximo
  ataque sofrido ou a próxima ação própria;
- **RECARREGAR** (grátis): +8 de energia (até o máximo).

**Estado:** `(casco A, casco B, energia A, energia B, escudo A, escudo B,
vez)`. **Término:** casco ≤ 0 ou 200 turnos (empate por exaustão).
**Valores:** vitória = `+1000 + (casco próprio − casco inimigo)`, derrota =
o simétrico.

### 8.3 Solução

**Negamax com poda alfa-beta.** A cada turno o sistema busca a ação que
maximiza o valor do estado do ponto de vista de quem joga, assumindo que o
adversário responde ótimo. A poda corta grande parte da árvore.

**Complexidade:** O(3^d) no pior caso (3 ações por nível); com alfa-beta, em
média ~O(√3^d) ≈ O(1,73^d). Com profundidade 8 e 3 ações, a árvore tem
3^8 = 6.561 folhas — instantâneo.

### 8.4 Exemplos

```
$ python main.py --offline duelo terre mars
Nave A (Earth): casco 87 | ataque 11 | energia 17
Nave B (Mars):   casco 70 | ataque 9  | energia 15
... (21 turnos, com os valores minimax de cada jogada) ...
Resultado: NAVE A (Earth) venceu | casco final A=42, B=-2
```

```
$ python main.py --offline duelo soleil mars    # Sol: raid boss, costuma empatar
```

### 8.5 Limitações

- sem aleatoriedade nem informação oculta (se houvesse, precisaria de
  **expectiminimax**);
- profundidade limitada — o horizonte é aproximado por uma heurística
  (diferença de cascos + energia + escudo);
- sem ações simultâneas; vale para qualquer duelo 1×1 com esse conjunto
  de ações.

---

## 9. Operações do sistema (Parte 1, mantidas)

### 9.1 Localizar por identificação

```bash
python main.py localizar plutao        # por id ou nome em português
python main.py localizar "lua"         # por nome (português ou inglês)
python main.py localizar Pluto         # inglês também funciona
```

### 9.2 Buscar por nome

```bash
python main.py buscar titan            # nome que contém o texto (substring)
python main.py prefixo tit             # nome que COMEÇA com o texto (Trie)
```

### 9.3 Listar por critérios

```bash
python main.py listar --tipo Moon --anfitriao terra
python main.py listar --tipo "Dwarf Planet" --raio-min 500
python main.py listar --gravidade-min 20 --gravidade-max 30
python main.py listar --temp-k-min 200 --temp-k-max 330 --massa-min 1e23
python main.py listar --descobridor Herschel --descoberto
```

Filtros: `--tipo`, `--anfitriao`, `--gravidade-min/max`, `--raio-min/max`,
`--temp-k-min/max`, `--massa-min/max`, `--descobridor`, `--descoberto`.
Quando há faixa numérica, a Árvore B do atributo mais seletivo faz o
pré-filtro (e a lista sai ordenada por ele).

### 9.4 Observatório virtual

`observatorio.py` + `GET /positions`: a partir de um lugar e horário, mostra
onde os corpos estão no céu (ascensão reta, declinação, azimut e altura) e
quais estão acima do horizonte.

```bash
python main.py observatorio
python main.py observatorio --lat -31.7719 --lon -52.3426 --elev 7
python main.py observatorio --fecha 2026-09-29T20:00:00 --zona -3
```

---

## 10. Como executar

Requisitos: **Python 3.8+** (só stdlib — `urllib`, `json`, `argparse`,
`heapq`, `array`, `math`). **Sem dependências externas** (ver
`requirements.txt`).

**Configurar a chave (uma vez).** A chave da API fica em `secrets.py`, na
raiz do projeto (no `.gitignore`). Sem `secrets.py`, o modo online falha e o
sistema cai no snapshot local — todos os comandos funcionam mesmo assim.

```python
# secrets.py  (NÃO fazer commit — já no .gitignore)
API_KEY = "a-sua-chave-pessoal-uuid"
```

```bash
# Modo online (Nível 1): consulta a API em tempo real
python main.py info
python main.py localizar plutao
python main.py plan --orcamento 100 --max 4
python main.py otimizar --orcamento 100 --max 4 --conferir

# Modo offline (Nível 2): usa data/snapshot.json
python main.py --offline info
python main.py --offline rota lune titan
python main.py --offline duelo terre mars

# Ajuda
python main.py -h
python main.py            # mostra a lista de comandos
```

Todos os comandos aceitam `--offline`.

**Arquivos ignorados pelo git** (`.gitignore`): `secrets.py` (chave),
`data/snapshot.json` (snapshot da API), `__pycache__/`, ambiente virtual.

---

## 11. Testes

Testes automáticos (81 casos, sem internet — leem `data/snapshot.json`):

```bash
python -m unittest discover -s tests -p "*.py"
```

| Arquivo | O que testa |
| --- | --- |
| `tests/hash.py` | Tabela Hash e métricas |
| `tests/menu.py` | Catálogo: localização, buscas, listas, contagens |
| `tests/gulosa.py` | Planejador guloso |
| `tests/trie.py` | Trie: inserção, prefixo, remoção, métrica de nós |
| `tests/btree.py` | Árvore B: faixa, duplicatas, mínimo/máximo, altura, splits |
| `tests/pd.py` | PD: respeita orçamento/missões, bate com a força bruta |
| `tests/rede.py` | Rede: Dijkstra, Kruskal, fluxo, articulação, ordenação topológica |
| `tests/minimax.py` | Duelo: ações, terminais, determinismo, jogada óbvia |

### 11.1 Casos de teste por linha de comando

**Caso usual de execução:**
```bash
python main.py --offline info
python main.py --offline localizar plutao
python main.py --offline prefixo mar
python main.py --offline plan --orcamento 100 --max 4
python main.py --offline otimizar --orcamento 100 --max 4
python main.py --offline rota terre jupiter
python main.py --offline transferir terre mars
python main.py --offline duelo terre mars
```

**Casos-limite:**
```bash
python main.py --offline rota terre terre                 # origem = destino (custo 0)
python main.py --offline transferir lune lune             # fluxo 0 (mesmo corpo)
python main.py --offline otimizar --orcamento 0.5 --max 4 # orçamento insuficiente -> plano vazio
python main.py --offline sequenciar --max 0              # sem destinos -> só montar + relatório
```

**Situação sem solução viável:**
```bash
python main.py --offline rota lune mars --evitar terre    # Lua isolada -> sem percurso
python main.py --offline sequenciar --deps "relatorio_final>montar_frota"  # ciclo -> sem sequência
```

**Entradas com diferentes tamanhos/configurações:**
```bash
python main.py --offline conectar                 # Sol + 8 planetas (9 nós)
python main.py --offline conectar --todos         # rede inteira (553 nós)
python main.py --offline otimizar --orcamento 500 --max 8             # orçamento largo
python main.py --offline otimizar --orcamento 100 --max 4 --um-por-anfitriao  # com 3.ª restrição
python main.py --offline listar --tipo Moon --gravidade-min 0.1       # subconjunto por filtro
```

**Verificação da consistência dos resultados:**
```bash
python main.py --offline otimizar --orcamento 100 --max 4 --conferir
# -> PD == força bruta nos 8 planetas (tratável); PD > guloso no catálogo inteiro
python main.py --offline comparar --tipo Planet --orcamento 5.5 --max 3
# -> mostra onde o guloso perde para o ótimo
python -m unittest discover -s tests -p "*.py"
# -> 81 testes passam (incl. consistência PD vs força bruta)
```

---

## 12. Módulos e responsabilidades

| Módulo | O que faz |
| --- | --- |
| `data_acquisition.py` | Pega os dados da API, lê, filtra e transforma nos modelos (Nível 1 online, backup Nível 2 offline) |
| `catalog.py` | Índices Hash (id/nome) + Trie (prefixo) + Árvore B (faixas numéricas); localização, buscas e listas |
| `hash_table.py` | Tabela Hash (encadeamento, FNV-1a, redimensionamento) com métricas |
| `trie.py` | Trie (busca por prefixo) com métrica de nós visitados |
| `btree.py` | Árvore B (índice ordenado, faixas, duplicatas) com altura e splits |
| `mission_planner.py` | Custos/benefícios, **guloso**, **força bruta** e **PD** (knapsack 0/1) |
| `exploration_network.py` | **Rede**: Dijkstra, Kruskal, Edmonds-Karp, Kahn (topológica) e análise |
| `fleet_combat.py` | **Opção D**: duelo de naves com Minimax + poda alfa-beta |
| `observatory.py` | Observatório virtual (posições dos corpos no céu) |
| `main.py` | Linha de comandos das Partes 1 e 2 |

---

## 13. Estratégias algorítmicas por módulo

| Módulo | Estratégia |
| --- | --- |
| Aquisição | leitura de JSON sem `dict` (JsonObject); fallback online → offline |
| Catálogo (busca exata) | Tabela Hash — O(1) médio |
| Catálogo (busca por prefixo) | Trie — O(L) por chave |
| Catálogo (faixas numéricas) | Árvore B (varredura em ordem com poda) — O(t·h + k) |
| Otimização de missões | **programação dinâmica** (knapsack 0/1, 2–3 restrições) — O(n·U·M); baseline guloso O(n log n) |
| Deslocamentos | **Dijkstra** com heap — O((V + E) log V) |
| Organização de atividades | **ordenação topológica de Kahn** + detecção de ciclo — O(V + E) |
| Conexões (infraestrutura) | **Kruskal** com Union-Find — O(E log E) |
| Transferência de recursos | **Edmonds-Karp** (BFS em capacidades residuais) — O(V·E²) |
| Análise da rede | Union-Find (componentes) + número ciclomático + pontos de articulação por remoção |
| Disputa (Opção D) | **Minimax / negamax com poda alfa-beta** — O(3^d), ~O(1,73^d) em média |