"""Catálogo do universo: índices e operações de busca.

As três estruturas do trabalho vivem aqui como índices:
  - Tabela Hash: índice por id (único) e por nome em português e
    inglês (sem acentos e sem maiúsculas) — localização instantânea;
  - Trie: os mesmos nomes, para a busca por PREFIXO ("mar" acha Marte,
    "tit" acha Titã e Titânia) sem varrer o catálogo inteiro;
  - Árvore B: um índice ordenado por atributo numérico (raio,
    gravidade, temperatura), para as consultas por faixa listarem só
    a janela pedida, já em ordem.

As buscas aceitam português e inglês, normalizados sem acentos e em
minúsculas (ex: "plutao" -> pluton). Com esses índices o sistema
localiza corpos, busca por texto e lista por critérios.
"""

import unicodedata

from solar_system.structures.btree import BTree
from solar_system.structures.hash_table import HashTable
from solar_system.structures.trie import Trie


# Nomes em português dos corpos principais (id da API -> nome em PT).
# É uma lista de pares.
_PORTUGUESE_NAMES = [
    ("mercure", "Mercúrio"),
    ("venus", "Vénus"),
    ("terre", "Terra"),
    ("mars", "Marte"),
    ("jupiter", "Júpiter"),
    ("saturne", "Saturno"),
    ("uranus", "Úrano"),
    ("neptune", "Neptuno"),
    ("pluton", "Plutão"),
    ("ceres", "Ceres"),
    ("eris", "Éris"),
    ("makemake", "Makemaké"),
    ("haumea", "Haumea"),
    ("soleil", "Sol"),
    ("lune", "Lua"),
    ("ganymede", "Ganimedes"),
    ("callisto", "Calisto"),
    ("europa", "Europa"),
    ("io", "Io"),
    ("titan", "Titã"),
    ("rhea", "Reia"),
    ("iapetus", "Jápeto"),
    ("dione", "Dione"),
    ("enceladus", "Encélado"),
    ("mimas", "Mimas"),
    ("triton", "Tritão"),
    ("titania", "Titânia"),
    ("oberon", "Oberon"),
    ("umbriel", "Umbriel"),
    ("ariel", "Ariel"),
    ("miranda", "Miranda"),
    ("phobos", "Fobos"),
    ("deimos", "Deimos"),
]


def _fold_accents(text):
    """Tira acentos do texto."""
    nfkd = unicodedata.normalize("NFKD", str(text))
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _normalize(text):
    """Padroniza para comparar: sem acentos, minúsculas, sem espaços nas pontas."""
    return _fold_accents(text).strip().lower()


def _pt_names_for(body_id):
    """Devolve os nomes em português de um corpo (lista, pode ser vazia)."""
    return [pt_name for api_id, pt_name in _PORTUGUESE_NAMES
            if api_id == body_id]


class Criteria:
    """As temperaturas são em kelvin (a unidade usada pela API)."""

    def __init__(self, body_type=None, host_id=None, min_gravity=None,
                 max_gravity=None, min_radius=None, max_radius=None,
                 min_temp_k=None, max_temp_k=None,
                 min_mass=None, max_mass=None,
                 discovered_by=None, has_discovery=False):
        self.body_type = body_type
        self.host_id = host_id
        self.min_gravity = min_gravity
        self.max_gravity = max_gravity
        self.min_radius = min_radius
        self.max_radius = max_radius
        self.min_temp_k = min_temp_k
        self.max_temp_k = max_temp_k
        self.min_mass = min_mass
        self.max_mass = max_mass
        self.discovered_by = discovered_by
        self.has_discovery = has_discovery

    def matches(self, body):
        if self.body_type and body.body_type != self.body_type:
            return False
        if self.host_id and body.around_planet_id != self.host_id:
            return False
        if self.min_gravity is not None and body.gravity < self.min_gravity:
            return False
        if self.max_gravity is not None and body.gravity > self.max_gravity:
            return False
        if self.min_radius is not None and body.mean_radius_km < self.min_radius:
            return False
        if self.max_radius is not None and body.mean_radius_km > self.max_radius:
            return False
        if self.min_temp_k is not None and (
                not body.has_temperature() or body.avg_temp_k < self.min_temp_k):
            return False
        if self.max_temp_k is not None and (
                not body.has_temperature() or body.avg_temp_k > self.max_temp_k):
            return False
        if self.min_mass is not None and body.mass_kg < self.min_mass:
            return False
        if self.max_mass is not None and body.mass_kg > self.max_mass:
            return False
        if self.discovered_by and self.discovered_by.lower() not in (
                body.discovered_by or "").lower():
            return False
        if self.has_discovery and not (body.discovered_by and body.discovery_date):
            return False
        return True


class Catalog:
    """Catálogo de corpos celestes indexado pelas três estruturas."""

    # atributos numéricos que ganham índice de Árvore B
    BTREE_ATTRIBUTES = ("radius", "gravity", "temp_k")

    def __init__(self):
        self._by_id = HashTable()
        self._by_name = HashTable()
        self._name_trie = Trie()
        self._btrees = []
        for attribute in self.BTREE_ATTRIBUTES:
            self._btrees.append((attribute, BTree()))
        self._bodies = []

    # ------------------------------------------------------------------ carga

    def load(self, bodies):
        """Carrega os corpos nos índices (hash, trie e árvores B)."""
        for body in bodies:
            self._by_id.insert(body.id, body)
            names = [body.english_name, body.name]
            names.extend(_pt_names_for(body.id))
            for raw_name in names:
                normalized = _normalize(raw_name)
                if normalized and not self._by_name.contains(normalized):
                    self._by_name.insert(normalized, body)
                if normalized and not self._name_trie.search(normalized):
                    self._name_trie.insert(normalized, body)
            self._index_in_btrees(body)
            self._bodies.append(body)

    @staticmethod
    def _attribute_value(body, attribute):
        if attribute == "radius":
            return body.mean_radius_km if body.has_radius() else None
        if attribute == "gravity":
            return body.gravity if body.gravity and body.gravity > 0 else None
        if attribute == "temp_k":
            return body.avg_temp_k if body.has_temperature() else None
        return None

    def _index_in_btrees(self, body):
        for attribute, tree in self._btrees:
            value = self._attribute_value(body, attribute)
            if value is not None:
                tree.insert(float(value), body)

    # -------------------------------------------------- localização por id

    def locate(self, identifier):
        """Acha um corpo por id ou por nome (português ou inglês).

        Não diferencia maiúsculas de minúsculas nem acentos. Só aceita
        português e inglês.
        """
        if not identifier:
            return None
        key = _normalize(identifier)
        found = self._by_id.get_or_default(key)
        if found is not None:
            return found
        return self._by_name.get_or_default(key)

    # ------------------------------------------------------- buscas por texto

    def search_name(self, query):
        """Corpos cujo nome (português ou inglês) contém o texto."""
        needle = _normalize(query)
        if not needle:
            return []
        results = []
        for body in self._bodies:
            haystack = _normalize(body.name + " " + body.english_name)
            pt_haystack = " ".join(_normalize(n) for n in _pt_names_for(body.id))
            if needle in haystack or needle in pt_haystack:
                results.append(body)
        return results

    def search_prefix(self, prefix):
        """Corpos cujo nome COMEÇA com o prefixo — busca via Trie.

        Percorre só os nós do prefixo, sem varrer o catálogo. Se um
        corpo tem vários nomes que casam (ex: "Terra" e "Earth"),
        aparece uma vez só.
        """
        needle = _normalize(prefix)
        if not needle:
            return []
        results = []
        seen = HashTable()
        for _, body in self._name_trie.starts_with(needle):
            if not seen.contains(body.id):
                seen.insert(body.id, True)
                results.append(body)
        return results

    # -------------------------------------------------------------- listados

    def range_bodies(self, attribute, low, high):
        """Corpos com o atributo numérico entre low e high, via Árvore B.

        Devolve a lista já ordenada pelo atributo. attribute é um dos
        indexados: "radius", "gravity", "temp_k".
        """
        for name, tree in self._btrees:
            if name == attribute:
                pairs = tree.range_query(float(low), float(high))
                bodies = []
                for _, values in pairs:
                    bodies.extend(values)
                return bodies
        raise ValueError("atributo sem índice: {0}".format(attribute))

    def list_bodies(self, criteria=None):
        """Corpos que passam em todos os filtros indicados.

        Quando a consulta tem faixa numérica, usa a Árvore B do
        atributo mais seletivo como pré-filtro (e a lista sai ordenada
        por ele); o resto dos critérios é aplicado por cima.
        """
        if criteria is None:
            criteria = Criteria()
        prefiltered = None
        best_fraction = 1.0
        for attribute, tree in self._btrees:
            criteria_min = getattr(criteria, "min_" + attribute)
            criteria_max = getattr(criteria, "max_" + attribute)
            if criteria_min is None and criteria_max is None:
                continue
            pairs = tree.range_query(
                float(criteria_min) if criteria_min is not None
                else float("-inf"),
                float(criteria_max) if criteria_max is not None
                else float("inf"),
            )
            candidates = []
            for _, values in pairs:
                candidates.extend(values)
            if len(candidates) < len(self._bodies) * best_fraction:
                best_fraction = len(candidates) / max(1, len(self._bodies))
                prefiltered = candidates
        if prefiltered is None:
            prefiltered = self._bodies
        return [body for body in prefiltered if criteria.matches(body)]

    def list_by_type(self, body_type):
        return [body for body in self._bodies if body.body_type == body_type]

    def list_planets(self):
        return self.list_by_type("Planet")

    def list_dwarf_planets(self):
        return self.list_by_type("Dwarf Planet")

    def list_moons(self, host_id=None):
        if host_id:
            return [body for body in self._bodies
                    if body.body_type == "Moon" and body.around_planet_id == host_id]
        return self.list_by_type("Moon")

    def list_asteroids(self):
        return self.list_by_type("Asteroid")

    def list_comets(self):
        return self.list_by_type("Comet")

    # ------------------------------------------------------------ agregações

    def count_by_type(self):
        """Conta corpos por tipo, usando uma Tabela Hash."""
        counts = HashTable()
        for body in self._bodies:
            current = counts.get_or_default(body.body_type, 0)
            counts.insert(body.body_type, current + 1)
        return counts

    def host_of(self, body):
        """Devolve o planeta anfitrião de uma lua (None se não tem)."""
        if not body.around_planet_id:
            return None
        return self.locate(body.around_planet_id)

    def all(self):
        return list(self._bodies)

    def __len__(self):
        return len(self._bodies)

    # --------------------------------------------------------- instrumentação

    def index_metrics(self):
        return self._by_id.metrics_report()

    def trie_metrics(self):
        return self._name_trie.metrics_report()

    def btree_metrics(self):
        """Relatório das Árvores B, um por atributo indexado."""
        reports = []
        for attribute, tree in self._btrees:
            reports.append((attribute, tree.metrics_report()))
        return reports
