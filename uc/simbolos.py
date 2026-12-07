"""Tabela de símbolos: um ``Env`` por bloco, encadeado ao bloco externo.

Como o compilador é de uma passada, cada escopo é descartado ao fechar o
bloco; antes disso ele é copiado para ``EscopoInfo`` (usado por ``--tabela``).
"""
from dataclasses import dataclass, field


@dataclass
class Simbolo:
    nome: str
    tipo: object
    offset: int
    linha: int
    usos: list = field(default_factory=list)


class Env:
    def __init__(self, prev=None, nivel=0):
        self.table = {}
        self.prev = prev
        self.nivel = nivel
        self.usage = 0

    def put(self, simbolo):
        if simbolo.nome in self.table:
            raise KeyError(simbolo.nome)
        self.table[simbolo.nome] = simbolo

    def get(self, nome):
        env = self
        while env is not None:
            if nome in env.table:
                return env.table[nome]
            env = env.prev
        return None


@dataclass
class SimboloInfo:
    nome: str
    tipo: str
    offset: int
    linha_decl: int
    usos: list


@dataclass
class EscopoInfo:
    nivel: int
    simbolos: list
    ordem: int = 0       # ordem de abertura do bloco no programa


def registrar(env, ordem=0):
    """Fotografia do escopo no momento em que o bloco fecha."""
    return EscopoInfo(
        nivel=env.nivel,
        ordem=ordem,
        simbolos=[SimboloInfo(s.nome, str(s.tipo), s.offset, s.linha, sorted(set(s.usos)))
                  for s in env.table.values()],
    )
