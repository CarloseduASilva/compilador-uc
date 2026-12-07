"""Decisão de projeto: o for é traduzido para o MVP do while equivalente.

``for (I; C; P) { S }`` gera exatamente o mesmo código que
``I; while (C) { S P; }`` — inclusive rótulos e offsets.

Exceções (documentadas em TestExcecoes):
* passo indireto (``a[k] += 1``): o for usa o temp do bloco que contém o for,
  o while reescrito usaria o temp do corpo; o código difere, o resultado não;
* corpo que redeclara a variável do passo: o for resolve o passo no escopo do
  for (como em C); o while reescrito mudaria o significado do programa.
"""
import unittest

from uc.sintatico import compilar

from .util import EXEMPLOS, ler, rodar

PARES = {
    "if_e_break_no_fim": (
        "{ int i; for (i = 0; i < 9; i += 1) { print(i); if (i == 3) break; } }",
        "{ int i; i = 0; while (i < 9) { print(i); if (i == 3) break; i += 1; } }",
    ),
    "if_else_no_fim": (
        "{ int i; int s; s = 0; for (i = 0; i < 4; i += 1) { if (i < 2) s += 1; else s += 10; } }",
        "{ int i; int s; s = 0; i = 0; while (i < 4) { if (i < 2) s += 1; else s += 10; i += 1; } }",
    ),
    "aninhado": (
        "{ int i; int j; for (i = 0; i < 3; i += 1) { for (j = 0; j < 3; j += 1) { print(j); } } }",
        "{ int i; int j; i = 0; while (i < 3) { j = 0; while (j < 3) { print(j); j += 1; } i += 1; } }",
    ),
    "bloco_interno_no_fim": (
        "{ int i; for (i = 0; i < 3; i += 1) { int x; x = i; { print(x); } } }",
        "{ int i; i = 0; while (i < 3) { int x; x = i; { print(x); } i += 1; } }",
    ),
    "do_while_no_fim": (
        "{ int i; int j; for (i = 0; i < 3; i += 1) { j = 0; do { j += 1; } while (j < i); } }",
        "{ int i; int j; i = 0; while (i < 3) { j = 0; do { j += 1; } while (j < i); i += 1; } }",
    ),
    "condicao_vazia": (
        "{ int i; i = 0; for (;;) { if (i == 5) break; i += 1; } }",
        "{ int i; i = 0; while (true) { if (i == 5) break; i += 1; } }",
    ),
}


class TestEquivalencia(unittest.TestCase):
    def test_soma_for_igual_soma_while(self):
        self.assertEqual(compilar(ler(EXEMPLOS / "soma_for.uc")).codigo,
                         compilar(ler(EXEMPLOS / "soma_while.uc")).codigo)

    def test_pares(self):
        for nome, (com_for, com_while) in PARES.items():
            with self.subTest(nome):
                self.assertEqual(compilar(com_for).codigo, compilar(com_while).codigo)


class TestExcecoes(unittest.TestCase):
    def test_passo_indireto_muda_o_temp_mas_nao_o_resultado(self):
        com_for = "{ int[2] a; a[0] = 0; for (; a[0] < 3; a[0] += 1) { int x; x = 1; } print(a[0]); }"
        com_while = "{ int[2] a; a[0] = 0; while (a[0] < 3) { int x; x = 1; a[0] += 1; } print(a[0]); }"
        self.assertNotEqual(compilar(com_for).codigo, compilar(com_while).codigo)
        self.assertEqual(rodar(com_for), rodar(com_while))
        self.assertEqual(rodar(com_for), ["3"])

    def test_passo_resolvido_no_escopo_do_for(self):
        # i do corpo é outra variável: o passo incrementa o i de fora
        fonte = "{ int i; int n; n = 0; for (i = 0; i < 3; i += 1) { int i; i = 100; n += 1; } print(n); }"
        self.assertEqual(rodar(fonte), ["3"])


if __name__ == "__main__":
    unittest.main()
