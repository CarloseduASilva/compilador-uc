"""Extensão: comando for (init; cond; passo) em todas as fases."""
import unittest

from uc.erros import CompileError
from uc.lexico import listar_tokens
from uc.sintatico import compilar

from .util import EXEMPLOS, ler, rodar


class TestLexico(unittest.TestCase):
    def test_for_e_palavra_reservada(self):
        self.assertEqual([t for _, t, _ in listar_tokens("for fora")], ["FOR", "ID"])


class TestExecucao(unittest.TestCase):
    def test_soma(self):
        self.assertEqual(rodar(ler(EXEMPLOS / "soma_for.uc")), ["55"])

    def test_aninhado_tabuada(self):
        fonte = """{ int i; int j;
          for (i = 1; i <= 3; i += 1) { for (j = 1; j <= 3; j += 1) { print(i * j); } } }"""
        self.assertEqual(rodar(fonte), ["1", "2", "3", "2", "4", "6", "3", "6", "9"])

    def test_break_no_interno_so_sai_do_interno(self):
        fonte = """{ int i; int j;
          for (i = 1; i <= 3; i += 1) {
            for (j = 1; j <= 3; j += 1) { if (j == 2) break; print(i * 10 + j); }
          } }"""
        self.assertEqual(rodar(fonte), ["11", "21", "31"])

    def test_corpo_termina_com_if(self):
        fonte = "{ int i; int s; s = 0; for (i = 0; i < 5; i += 1) { if (i == 2) s += 100; } print(s); print(i); }"
        self.assertEqual(rodar(fonte), ["100", "5"])

    def test_corpo_termina_com_if_else(self):
        fonte = "{ int i; int s; s = 0; for (i = 0; i < 4; i += 1) { if (i < 2) s += 1; else s += 10; } print(s); }"
        self.assertEqual(rodar(fonte), ["22"])

    def test_do_while_dentro_do_corpo(self):
        fonte = """{ int i; int j;
          for (i = 0; i < 3; i += 1) { j = 0; do { j += 1; } while (j < i); print(j); } }"""
        self.assertEqual(rodar(fonte), ["1", "1", "2"])

    def test_corpo_e_do_while_sem_bloco_do_for(self):
        # o '{' aqui é do do-while, não o corpo direto do for
        fonte = "{ int i; for (i = 0; i < 2; i += 1) do { print(i); } while (false); }"
        self.assertEqual(rodar(fonte), ["0", "1"])

    def test_partes_vazias(self):
        self.assertEqual(rodar("{ int i; i = 0; for (; i < 3; ) { i += 1; } print(i); }"), ["3"])

    def test_condicao_vazia_com_break(self):
        self.assertEqual(rodar("{ int i; i = 0; for (;;) { if (i == 5) break; i += 1; } print(i); }"), ["5"])

    def test_passo_indireto(self):
        fonte = "{ int[2] a; int k; k = 0; a[0] = 0; for (; a[0] < 3; a[0] += 1) { k += 10; } print(k); print(a[0]); }"
        self.assertEqual(rodar(fonte), ["30", "3"])

    def test_corpo_sem_bloco(self):
        self.assertEqual(rodar("{ int i; int s; s = 0; for (i = 0; i < 4; i += 1) s += i; print(s); }"), ["6"])

    def test_aninhado_sem_bloco(self):
        fonte = "{ int i; int j; int s; s = 0; for (i = 0; i < 3; i += 1) for (j = 0; j < 3; j += 1) s += 1; print(s); }"
        self.assertEqual(rodar(fonte), ["9"])

    def test_for_como_ramo_then(self):
        self.assertEqual(rodar("{ int i; if (true) for (i = 0; i < 3; i += 1) ; else print(99); print(i); }"), ["3"])

    def test_passo_usa_variavel_do_escopo_do_for(self):
        # o corpo declara outro i; o passo continua usando o i de fora
        fonte = "{ int i; int n; n = 0; for (i = 0; i < 3; i += 1) { int i; i = 100; n += 1; } print(n); print(i); }"
        self.assertEqual(rodar(fonte), ["3", "3"])

    def test_corpo_nao_executa_quando_condicao_falsa(self):
        self.assertEqual(rodar("{ int i; for (i = 5; i < 3; i += 1) { print(i); } print(i); }"), ["5"])


class TestErros(unittest.TestCase):
    def _erro(self, fonte):
        with self.assertRaises(CompileError) as ctx:
            compilar(fonte)
        return ctx.exception

    def test_condicao_nao_booleana(self):
        e = self._erro("{ int i;\n for (i = 0; i; i += 1) ; }")
        self.assertEqual((e.fase, e.linha), ("semântico", 2))
        self.assertIn("a expressão não tem valor booleano", str(e))

    def test_variavel_nao_declarada_no_passo(self):
        e = self._erro("{ int i;\n for (i = 0; i < 3; k += 1) ; }")
        self.assertEqual((e.fase, e.linha), ("semântico", 2))
        self.assertIn("variável k não declarada", str(e))

    def test_virgula_no_lugar_de_ponto_e_virgula(self):
        e = self._erro("{ int i;\n for (i = 0, i < 3; i += 1) ; }")
        self.assertEqual((e.fase, e.linha), ("sintático", 2))

    def test_break_depois_do_for_esta_fora_de_laco(self):
        e = self._erro("{ int i; for (i = 0; i < 1; i += 1) ;\n break; }")
        self.assertIn("break fora de um laço", str(e))

    def test_compilador_do_modulo_4_nao_tinha_for(self):
        # 'for' agora é reservado: não pode mais ser nome de variável
        e = self._erro("{ int for; }")
        self.assertEqual(e.fase, "sintático")


if __name__ == "__main__":
    unittest.main()
