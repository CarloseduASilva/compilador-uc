"""Auxiliares dos testes."""
import re
import subprocess
import sys
from pathlib import Path

from uc.mepa import executar
from uc.sintatico import compilar

RAIZ = Path(__file__).resolve().parent.parent
VALIDOS = RAIZ / "corpus" / "validos"
ERROS = RAIZ / "corpus" / "erros"
REFERENCIA = RAIZ / "corpus" / "referencia"
EXEMPLOS = RAIZ / "exemplos"

COM_FLOAT = {"real_eof", "real_expr", "real_expo_comentarios", "record_two_fields"}


def ler(caminho):
    return Path(caminho).read_text(encoding="utf-8")


def compilar_arquivo(caminho, **kw):
    return compilar(ler(caminho), **kw)


def rodar(fonte, entrada=""):
    """Compila e executa; falha (AssertionError) se o MEPA acusar erro."""
    exe = executar(compilar(fonte).codigo, entrada)
    assert exe.erro is None, f"erro no MEPA: {exe.erro}"
    return exe.saida


def _texto(dados):
    # no Windows a saída em modo texto vem com CR LF
    return dados.decode("utf-8", "replace").replace("\r\n", "\n")


def cli(*args, entrada=None, env=None):
    """Roda ``python uc.py ...`` e devolve (código, stdout, stderr)."""
    p = subprocess.run([sys.executable, str(RAIZ / "uc.py"), *map(str, args)], cwd=RAIZ,
                       input=(entrada or "").encode(), capture_output=True, env=env)
    return p.returncode, _texto(p.stdout), _texto(p.stderr)


def normalizar(linhas):
    """MVP sem comentários/indentação, rótulos em linha própria, sem CONV e
    com rótulos renomeados pela ordem de aparição (L1, L2, ...)."""
    instrs = []
    for linha in linhas:
        linha = linha.split(";")[0].strip()
        if not linha:
            continue
        m = re.match(r"^(L\d+):\s*(.*)$", linha)
        if m:
            instrs.append(m.group(1) + ":")
            linha = m.group(2).strip()
            if not linha or linha == "NADA":
                continue
        if linha == "CONV":
            continue
        instrs.append(" ".join(linha.split()))
    nomes = {}
    for i in instrs:
        for r in re.findall(r"\bL\d+\b", i):
            nomes.setdefault(r, f"L{len(nomes) + 1}")
    return [re.sub(r"\bL\d+\b", lambda m: nomes[m.group(0)], i) for i in instrs]
