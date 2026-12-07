"""Regressões dos achados da revisão independente de código (07/12)."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from uc import arvore
from uc.erros import CompileError
from uc.gerador import Gerador
from uc.sintatico import compilar

from .util import RAIZ, cli, normalizar, rodar


def _arquivo(teste, conteudo: bytes):
    d = tempfile.TemporaryDirectory()
    teste.addCleanup(d.cleanup)
    caminho = Path(d.name) / "prog.uc"
    caminho.write_bytes(conteudo)
    return caminho


class TestBreakLiberaBlocos(unittest.TestCase):
    """break saía dos blocos sem o DMEM deles: a pilha crescia a cada saída."""

    LACO = "{ int i; int j; int s; s = 0; for (i = 0; i < 1100; i += 1) { %s s += 1; } print(s); }"

    def test_for_com_break_1100_vezes(self):
        self.assertEqual(rodar(self.LACO % "for (j = 0; ; j += 1) { if (j == 1) break; }"), ["1100"])

    def test_while_com_break_1100_vezes(self):
        self.assertEqual(rodar(self.LACO % "j = 0; while (true) { if (j == 1) break; j += 1; }"), ["1100"])

    def test_do_while_com_break_1100_vezes(self):
        self.assertEqual(rodar(self.LACO % "do { int x; break; } while (true);"), ["1100"])

    def test_break_desaloca_todos_os_blocos_que_abandona(self):
        # bloco do corpo: x + temp = 8; bloco interno: y + temp = 8
        i = normalizar(compilar("{ while (true) { int x; { int y; break; } } }").codigo)
        k = i.index("DMEM 16")
        self.assertTrue(i[k + 1].startswith("DSVS"), i)

    def test_break_sem_bloco_no_meio_nao_desaloca(self):
        i = normalizar(compilar("{ while (true) break; }").codigo)
        self.assertNotIn("DMEM 0", i)
        self.assertEqual(sum(1 for x in i if x.startswith("DMEM")), 1)   # só o do programa


class TestArvore(unittest.TestCase):
    """A árvore achatava o corpo de for/if/while como irmão do cabeçalho."""

    FONTE = ("{ int i; int j; int s; s = 0;\n"
             "  for (i = 0; i < 3; i += 1)\n"
             "    for (j = 0; j < 3; j += 1)\n"
             "      if (j < i) s += 1;\n"
             "  print(s); }")

    def _primeiro_for(self, fonte):
        raiz = compilar(fonte, arvore_sintatica=True).arvore
        return next(n for n in arvore.subarvores(raiz, "stmt")
                    if n.filhos and n.filhos[0].simbolo == "for_head")

    @staticmethod
    def _filhos_do_topo(texto):
        return [l.split()[1] for l in texto.splitlines()[1:] if l.startswith(("├─", "└─"))]

    def test_corpo_do_for_e_um_stmt_filho(self):
        texto = arvore.renderizar(self._primeiro_for(self.FONTE))
        self.assertEqual(self._filhos_do_topo(texto), ["for_head", "stmt"])
        self.assertEqual(len(re.findall(r"─ stmt\b", texto)), 3)   # for interno, if, atribuição

    def test_corpo_em_bloco_aparece_como_stmt_bloco(self):
        fonte = "{ int i; int s; s = 0; for (i = 0; i < 3; i += 1) { s += i; } }"
        texto = arvore.renderizar(self._primeiro_for(fonte))
        self.assertEqual(self._filhos_do_topo(texto), ["for_head", "stmt"])
        self.assertIn("stmt ⇒ block", texto)

    def test_listas_continuam_achatadas(self):
        raiz = compilar("{ int a; a = 1; a = 2; a = 3; }", arvore_sintatica=True).arvore
        texto = arvore.renderizar(raiz)
        self.assertEqual(texto.count("─ stmts"), 1)
        self.assertEqual(texto.count("ASSIGN"), 3)


class TestFor(unittest.TestCase):
    def test_for_como_ramo_then_com_bloco(self):
        fonte = "{ int i; int s; s = 0; if (true) for (i = 0; i < 3; i += 1) { s += i; } else s = 99; print(s); }"
        self.assertEqual(rodar(fonte), ["3"])

    def test_for_for_com_bloco(self):
        fonte = "{ int i; int j; int s; s = 0; for (i = 0; i < 2; i += 1) for (j = 0; j < 3; j += 1) { s += 1; } print(s); }"
        self.assertEqual(rodar(fonte), ["6"])

    def test_estado_nao_vaza_apos_erro_dentro_do_for(self):
        fonte = "{ int i; int s; s = 0; for (i = 0; i < 3; i += 1) { if (i == 1) break; s += i; } }"
        primeira = compilar(fonte).codigo
        for ruim in ("{ int i; for (i = 0; i < 3; k += 1) { } }",
                     "{ int i; for (i = 0; i < 3; i += 1) { x = 1; } }",
                     "{ int i; for (i = 0; i < 3; i += 1) { break; i = true; } }",
                     "{ int i; for (i = 0; i < 3; i += 1) {"):
            with self.subTest(ruim):
                with self.assertRaises(CompileError):
                    compilar(ruim)
                self.assertEqual(compilar(fonte).codigo, primeira)


class TestGerador(unittest.TestCase):
    def test_cortar_e_reemitir(self):
        g = Gerador()
        g.emit("A")
        g.emit("B")
        g.emit("C", comment="c")
        trecho = g.cortar(1)
        self.assertEqual([i["op"] for i in g.code], ["A"])
        g.emit_here("L9")                       # rótulo pendente vai para o 1º reemitido
        g.reemitir(trecho)
        self.assertEqual(g.formatar(), ["A", "L9: B", "C\t; c"])

    def test_cortar_recusa_trecho_com_rotulo(self):
        g = Gerador()
        g.emit("A")
        g.emit_here("L1")
        g.emit("B")
        with self.assertRaises(RuntimeError):
            g.cortar(1)

    def test_cortar_recusa_desvio_pendente(self):
        g = Gerador()
        g.emit_marked("DSVF")
        with self.assertRaises(RuntimeError):
            g.cortar(0)


class TestCli(unittest.TestCase):
    def test_fonte_utf8_com_bom(self):
        prog = _arquivo(self, "﻿{ int x; x = 4; x *= 2; print(x); }".encode("utf-8"))
        cod, out, err = cli(prog, "--run")
        self.assertEqual((cod, out.splitlines()[0]), (0, "8"), err)

    def test_fonte_utf16_da_erro_claro(self):
        prog = _arquivo(self, "{ int x; }".encode("utf-16"))
        cod, _, err = cli(prog)
        self.assertEqual(cod, 1)
        self.assertNotIn("Traceback", err)
        self.assertIn("UTF-8", err)

    def test_entrada_fechada_sem_traceback(self):
        prog = _arquivo(self, b"{ int n; read(n); print(n); }")
        p = subprocess.run([sys.executable, str(RAIZ / "uc.py"), str(prog), "--run"], cwd=RAIZ,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        err = p.stderr.decode("utf-8", "replace")
        self.assertEqual(p.returncode, 1)
        self.assertNotIn("Traceback", err)

    def test_tabela_na_ordem_dos_blocos(self):
        prog = _arquivo(self, b"{ int a; { int b; { int c; } } { int d; } }")
        cod, out, _ = cli(prog, "--tabela")
        self.assertEqual(cod, 0)
        nomes = re.findall(r"^\s+([abcd])\s+int", out, flags=re.M)
        self.assertEqual(nomes, ["a", "b", "c", "d"])


if __name__ == "__main__":
    unittest.main()
