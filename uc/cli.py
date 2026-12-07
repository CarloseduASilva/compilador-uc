"""Linha de comando: compila um programa µC e mostra o resultado de cada fase.

    python uc.py prog.uc                 # código MVP na saída padrão
    python uc.py prog.uc -o prog.mepa    # grava o MVP em arquivo
    python uc.py prog.uc --tokens        # fase léxica
    python uc.py prog.uc --arvore        # fase sintática
    python uc.py prog.uc --tabela        # fase semântica
    python uc.py prog.uc --run           # compila e executa no MEPA
    python uc.py prog.uc --fases         # todas as fases, em ordem
"""
import argparse
import os
import sys
from pathlib import Path

from . import arvore as arv
from .erros import CompileError
from .lexico import listar_tokens
from .mepa import executar
from .sintatico import compilar

LARGURA = 78


def _configurar_saida():
    for fluxo in (sys.stdout, sys.stderr):
        if not fluxo.isatty() and "PYTHONIOENCODING" not in os.environ:
            fluxo.reconfigure(encoding="utf-8")
        fluxo.reconfigure(errors="replace")


def _cabecalho(texto):
    print()
    print("═" * LARGURA)
    print(f"  {texto}")
    print("═" * LARGURA)


# ------------------------------------------------------------
# Apresentação de cada fase
# ------------------------------------------------------------

def mostrar_tokens(fonte):
    """Tokens agrupados pela linha do fonte em que aparecem."""
    linhas_fonte = fonte.splitlines()
    por_linha = {}
    for linha, tipo, lexema in listar_tokens(fonte):
        por_linha.setdefault(linha, []).append((tipo, lexema))
    total = 0
    for linha in sorted(por_linha):
        texto = linhas_fonte[linha - 1].strip() if linha <= len(linhas_fonte) else ""
        print(f"linha {linha:<3} │ {texto}")
        partes = []
        for tipo, lexema in por_linha[linha]:
            if tipo == lexema:
                partes.append(f"'{tipo}'")
            elif tipo in ("ID", "NUM", "REAL", "CHARLIT"):
                partes.append(f"{tipo}({lexema})")
            else:
                partes.append(tipo)
        total += len(partes)
        print(" " * 10 + "│   " + "  ".join(partes))
    print(f"\n{total} tokens")


def _comandos_for(raiz):
    """Subárvores ``stmt → for_head stmt`` (para focar a árvore no for)."""
    return [n for n in arv.subarvores(raiz, "stmt")
            if n.filhos and n.filhos[0].simbolo == "for_head"]


def mostrar_arvore(raiz, completa=False, so_for=False):
    alvos = _comandos_for(raiz) if so_for else []
    if not alvos:
        print(arv.renderizar(raiz, completa=completa))
        return
    for no in alvos[:1]:
        print(arv.renderizar(no, completa=completa))


def mostrar_tabela(escopos):
    for escopo in sorted(escopos, key=lambda e: e.ordem):
        print(f"Escopo de nível {escopo.nivel}" + ("  (bloco do programa)" if escopo.nivel == 1 else ""))
        if not escopo.simbolos:
            print("    (nenhuma variável declarada)")
            continue
        print(f"    {'nome':<8} {'tipo':<16} {'offset':>6}   {'declarada':>9}   usada nas linhas")
        for s in escopo.simbolos:
            usos = ", ".join(map(str, s.usos)) or "—"
            print(f"    {s.nome:<8} {s.tipo:<16} {s.offset:>6}   {s.linha_decl:>9}   {usos}")


def mostrar_codigo(codigo):
    for linha in codigo:
        print(linha)


def _entrada_programa(codigo, entrada_arg):
    """Valores para os LEIT: --entrada, senão a entrada padrão (pipe ou teclado).

    Só toca na entrada padrão se o programa lê algo; um pipe aberto (como num
    script) bloquearia para sempre num programa sem read.
    """
    if entrada_arg is not None:
        return entrada_arg.replace(",", " ")
    if not any(l.split(":")[-1].strip().startswith("LEIT") for l in codigo):
        return ""
    if not sys.stdin.isatty():
        return sys.stdin.read()
    try:
        return input("entrada do programa (valores separados por espaço)> ")
    except (EOFError, KeyboardInterrupt):
        print(flush=True)           # o erro não fica na mesma linha do prompt
        return None


def _interromper(erro):
    """Mostra o erro de compilação (stderr) e encerra com código 1."""
    sys.stdout.flush()
    print(erro, file=sys.stderr)
    sys.stderr.flush()
    print("\ncompilação interrompida: nenhum código MVP foi gerado")
    return 1


def mostrar_fases(fonte, entrada_arg):
    """Todas as fases em ordem; num erro, para no cabeçalho da fase que falhou.

    As fases 2, 3 e 4 rodam juntas, numa única passada do parser; aqui elas
    são exibidas separadamente para a inspeção.
    """
    _cabecalho("1. ANÁLISE LÉXICA — tokens")
    try:
        mostrar_tokens(fonte)
        r = compilar(fonte, arvore_sintatica=True)
    except CompileError as e:
        if e.fase in ("sintático", "semântico"):
            _cabecalho("2. ANÁLISE SINTÁTICA — árvore")
            if e.fase == "semântico":
                print("(sintaxe e semântica são verificadas na mesma passada:"
                      " a árvore ficou incompleta)")
                _cabecalho("3. ANÁLISE SEMÂNTICA — tabela de símbolos")
        return _interromper(e)
    _cabecalho("2. ANÁLISE SINTÁTICA — árvore" + (" do comando for" if _comandos_for(r.arvore) else ""))
    mostrar_arvore(r.arvore, so_for=True)
    _cabecalho("3. ANÁLISE SEMÂNTICA — tabela de símbolos")
    mostrar_tabela(r.escopos)
    _cabecalho("4. GERAÇÃO DE CÓDIGO — MVP (MEPA 5.0)")
    mostrar_codigo(r.codigo)
    _cabecalho("5. EXECUÇÃO NO MEPA")
    return rodar(r.codigo, _entrada_programa(r.codigo, entrada_arg))


def rodar(codigo, entrada):
    if entrada is None:
        print("erro: o programa lê valores, mas nenhuma entrada foi fornecida (use --entrada)",
              file=sys.stderr)
        return 1
    exe = executar(codigo, entrada)
    for valor in exe.saida:
        print(valor)
    if exe.erro:
        print(f"erro de execução no MEPA: {exe.erro}", file=sys.stderr)
        return 1
    print(f"\n({exe.instrucoes} instruções executadas pelo MEPA)")
    return 0


# ------------------------------------------------------------
# Programa principal
# ------------------------------------------------------------

def main(argv=None):
    _configurar_saida()
    ap = argparse.ArgumentParser(prog="uc.py", description="Compilador µC → MVP (MEPA 5.0)")
    ap.add_argument("fonte", help="arquivo .uc")
    ap.add_argument("-o", "--output", help="grava o código MVP neste arquivo")
    ap.add_argument("--tokens", action="store_true", help="mostra os tokens (fase léxica)")
    ap.add_argument("--arvore", action="store_true", help="mostra a árvore sintática")
    ap.add_argument("--arvore-completa", action="store_true", help="árvore sem colapsar nós")
    ap.add_argument("--arvore-for", action="store_true", help="árvore só do primeiro comando for")
    ap.add_argument("--tabela", action="store_true", help="mostra a tabela de símbolos")
    ap.add_argument("--run", action="store_true", help="executa o código gerado no MEPA")
    ap.add_argument("--entrada", help="valores lidos pelo programa (ex.: \"30\" ou \"3,4\")")
    ap.add_argument("--fases", action="store_true", help="todas as fases, em ordem")
    a = ap.parse_args(argv)

    try:
        fonte = Path(a.fonte).read_text(encoding="utf-8-sig")   # aceita BOM
    except OSError as e:
        print(f"erro ao abrir {a.fonte!r}: {e.strerror}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print(f"erro ao ler {a.fonte!r}: o arquivo não está em UTF-8", file=sys.stderr)
        return 1

    if a.fases:
        return mostrar_fases(fonte, a.entrada)

    quer_arvore = a.arvore or a.arvore_completa or a.arvore_for
    try:
        if a.tokens:
            mostrar_tokens(fonte)
        r = compilar(fonte, arvore_sintatica=quer_arvore)
    except CompileError as e:
        print(e, file=sys.stderr)
        return 1

    if a.output:
        Path(a.output).write_text("\n".join(r.codigo) + "\n", encoding="utf-8")

    if quer_arvore:
        mostrar_arvore(r.arvore, completa=a.arvore_completa, so_for=a.arvore_for)
    if a.tabela:
        mostrar_tabela(r.escopos)
    if a.run:
        return rodar(r.codigo, _entrada_programa(r.codigo, a.entrada))
    if not (a.tokens or quer_arvore or a.tabela or a.output):
        mostrar_codigo(r.codigo)
    return 0
