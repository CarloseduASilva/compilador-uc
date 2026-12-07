"""Execução do código gerado no interpretador MEPA 5.0 (pasta ``mepa/``).

O MEPA sempre termina com código 0, mesmo em erro (ele engole ``SystemExit``).
Por isso o sucesso é decidido pelo stderr: a última linha precisa ser
"N instruções executadas" e nenhuma mensagem de erro pode aparecer.
"""
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MEPA = RAIZ / "mepa" / "mepa_pt.py"
_EXECUTADAS = re.compile(r"^(\d+) instruções executadas$")


@dataclass
class Execucao:
    saida: list          # valores impressos por IMPR, um por linha
    instrucoes: int | None
    erro: str | None     # mensagem do MEPA, ou None se executou até PARA


def executar(codigo, entrada="", limite=100000, pilha=2000):
    """Executa uma listagem MEPA (lista de linhas) e devolve ``Execucao``."""
    with tempfile.NamedTemporaryFile("w", suffix=".mepa", delete=False, encoding="utf-8") as tmp:
        tmp.write("\n".join(codigo) + "\n")
        caminho = tmp.name
    # O LEIT do MEPA descarta o último caractere de cada linha (supõe '\n'):
    # sem a quebra final, "21" seria lido como 2.
    if not entrada.endswith("\n"):
        entrada += "\n"
    try:
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        proc = subprocess.run(
            [sys.executable, str(MEPA), "--progfile", caminho, "--silent",
             "--limit", str(limite), "--stacksize", str(pilha)],
            input=entrada.encode("utf-8"), capture_output=True, env=env, cwd=str(RAIZ / "mepa"),
        )
    finally:
        os.unlink(caminho)
    saida = proc.stdout.decode("utf-8", errors="replace").split()
    linhas_err = [l.strip() for l in proc.stderr.decode("utf-8", errors="replace").splitlines() if l.strip()]
    instrucoes, erro = None, None
    if linhas_err:
        m = _EXECUTADAS.match(linhas_err[-1])
        if m:
            instrucoes = int(m.group(1))
        mensagens = [l for l in linhas_err if not _EXECUTADAS.match(l)]
        if mensagens:
            erro = " | ".join(mensagens)
    if instrucoes is None and erro is None:
        erro = "o MEPA não informou o término da execução"
    return Execucao(saida, instrucoes, erro)
