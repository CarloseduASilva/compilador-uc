"""Árvore sintática concreta capturada durante o parse LALR.

O compilador é de uma passada e não constrói AST. Para mostrar a árvore,
o ``callable`` de cada produção do parser é envolvido: depois da ação
semântica original, o envolvida monta um nó com os filhos da produção
(tokens viram folhas; não terminais trazem o nó guardado no ``YaccSymbol``).
As ações semânticas não mudam, e com a captura desligada nada é montado.
"""
from contextlib import contextmanager
from dataclasses import dataclass, field

from ply.lex import LexToken


@dataclass
class No:
    simbolo: str
    filhos: list = field(default_factory=list)
    valor: str | None = None   # só nas folhas (tokens)

    @property
    def folha(self):
        return self.valor is not None


class _Captura:
    def __init__(self):
        self.raiz = None


_ATIVA = None  # _Captura corrente, ou None


def instrumentar(parser):
    """Envolve as ações de todas as produções do parser (uma vez só)."""
    for prod in parser.productions:
        if prod.callable is None or getattr(prod.callable, "_instrumentado", False):
            continue
        prod.callable = _envolver(prod.callable)


def _envolver(acao):
    def envolvida(p):
        acao(p)
        captura = _ATIVA
        if captura is None:
            return
        filhos = []
        for sim in p.slice[1:]:
            if isinstance(sim, LexToken):
                filhos.append(No(sim.type, valor=str(sim.value)))
            else:
                filhos.append(getattr(sim, "_no", No(sim.type)))
        no = No(p.slice[0].type, filhos)
        p.slice[0]._no = no
        if no.simbolo == "program":
            captura.raiz = no
    envolvida._instrumentado = True
    return envolvida


@contextmanager
def capturando(ligada):
    global _ATIVA
    captura = _Captura()
    anterior, _ATIVA = _ATIVA, (captura if ligada else None)
    try:
        yield captura
    finally:
        _ATIVA = anterior


# ------------------------------------------------------------
# Impressão
# ------------------------------------------------------------

def _tem_folha(no):
    return no.folha or any(_tem_folha(f) for f in no.filhos)


# Só as listas são achatadas. Um comando dentro de outro (o corpo em
# stmt → for_head stmt) tem o mesmo símbolo do pai, mas é um nível da árvore.
LISTAS = {"stmts", "decls", "id_list"}


def _filhos_visiveis(no):
    """Achata listas recursivas (stmts → stmts stmt) e oculta ramos sem tokens."""
    saida = []
    for f in no.filhos:
        if not f.folha and f.simbolo == no.simbolo and no.simbolo in LISTAS:
            saida.extend(_filhos_visiveis(f))
        elif _tem_folha(f):
            saida.append(f)
    return saida


def _rotulo_folha(f):
    if f.simbolo == f.valor:          # literal: '{', ';', '+' ...
        return f"'{f.valor}'"
    return f"{f.simbolo} {f.valor}"


def _cadeia(no):
    """Colapsa produções unitárias: bool ⇒ … ⇒ factor."""
    nomes = [no.simbolo]
    while True:
        vis = _filhos_visiveis(no)
        if len(vis) == 1 and not vis[0].folha:
            no = vis[0]
            nomes.append(no.simbolo)
        else:
            break
    rotulo = nomes[0] if len(nomes) == 1 else (
        " ⇒ ".join(nomes) if len(nomes) <= 2 else f"{nomes[0]} ⇒ … ⇒ {nomes[-1]}")
    return rotulo, no


def renderizar(raiz, completa=False):
    """Texto da árvore com ├─ └─. ``completa`` mostra todos os nós."""
    linhas = []

    def visitar(no, prefixo, ultimo, topo):
        conector = "" if topo else ("└─ " if ultimo else "├─ ")
        if no.folha:
            linhas.append(prefixo + conector + _rotulo_folha(no))
            return
        if completa:
            rotulo, alvo, filhos = no.simbolo, no, no.filhos
        else:
            rotulo, alvo = _cadeia(no)
            filhos = _filhos_visiveis(alvo)
            if len(filhos) == 1 and filhos[0].folha:
                linhas.append(prefixo + conector + f"{rotulo}: {_rotulo_folha(filhos[0])}")
                return
        linhas.append(prefixo + conector + rotulo + ("  (ε)" if completa and not filhos else ""))
        novo_prefixo = prefixo + ("" if topo else ("   " if ultimo else "│  "))
        for i, f in enumerate(filhos):
            visitar(f, novo_prefixo, i == len(filhos) - 1, False)

    visitar(raiz, "", True, True)
    return "\n".join(linhas)


def subarvores(raiz, simbolo):
    """Todas as subárvores cuja raiz é ``simbolo`` (ex.: o comando ``for``)."""
    achadas = []

    def visitar(no):
        if no.simbolo == simbolo:
            achadas.append(no)
        for f in no.filhos:
            visitar(f)

    visitar(raiz)
    return achadas
