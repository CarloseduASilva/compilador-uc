"""Extensão: atribuição composta += -= *= /= em todas as fases."""
import unittest

from uc.erros import CompileError
from uc.lexico import listar_tokens
from uc.sintatico import compilar

from .util import normalizar, rodar


def _instrs(fonte):
    return normalizar(compilar(fonte).codigo)


class TestLexico(unittest.TestCase):
    def test_tokens_compostos(self):
        tipos = [t for _, t, _ in listar_tokens("x += 1; x -= 1; x *= 2; x /= 2; x = 1;")]
        for tok in ("PLUS_ASSIGN", "MINUS_ASSIGN", "TIMES_ASSIGN", "DIV_ASSIGN", "ASSIGN"):
            self.assertIn(tok, tipos)

    def test_sem_espaco_e_um_token_so(self):
        self.assertEqual([t for _, t, _ in listar_tokens("x+=1")], ["ID", "PLUS_ASSIGN", "NUM"])


class TestExecucao(unittest.TestCase):
    def test_escalar_quatro_operadores(self):
        fonte = "{ int x; x = 10; x += 5; print(x); x -= 3; print(x); x *= 2; print(x); x /= 4; print(x); }"
        self.assertEqual(rodar(fonte), ["15", "12", "24", "6"])

    def test_arranjo(self):
        self.assertEqual(rodar("{ int[3] a; int i; i = 1; a[i] = 4; a[i] += 3; print(a[1]); }"), ["7"])

    def test_arranjo_indice_aninhado(self):
        fonte = "{ int[3] a; int[3] b; b[0] = 2; a[2] = 1; a[b[0]] *= 9; print(a[2]); }"
        self.assertEqual(rodar(fonte), ["9"])

    def test_lado_direito_le_o_proprio_arranjo(self):
        self.assertEqual(rodar("{ int[3] a; a[2] = 7; a[2] += a[2] * 2; print(a[2]); }"), ["21"])

    def test_registro(self):
        self.assertEqual(rodar("{ record { int a; } r; r.a = 1; r.a += 41; print(r.a); }"), ["42"])

    def test_ponteiro(self):
        self.assertEqual(rodar("{ int x; int # p; x = 3; p = &x; #p += 4; print(x); }"), ["7"])

    def test_bloco_interno_usa_seu_temp(self):
        self.assertEqual(rodar("{ int[2] a; a[1] = 1; { int y; y = 5; a[1] += y; } print(a[1]); }"), ["6"])


class TestCodigo(unittest.TestCase):
    def test_escalar_carrega_opera_armazena(self):
        i = _instrs("{ int x; x += 5; }")
        k = i.index("CRVL 0,0")
        self.assertEqual(i[k:k + 4], ["CRVL 0,0", "CRCT 5", "SOMA", "ARMZ 0,0"])

    def test_indireto_usa_crvi_pelo_temp(self):
        i = _instrs("{ int[3] a; a[1] -= 2; }")   # a: 0..11, temp: 12
        k = i.index("ARMZ 0,12")
        self.assertEqual(i[k:k + 5], ["ARMZ 0,12", "CRVI 0,12", "CRCT 2", "SUBT", "ARMI 0,12"])

    def test_composta_equivale_a_forma_longa(self):
        curta = _instrs("{ int x; x = 2; x *= 3 + x; }")
        longa = _instrs("{ int x; x = 2; x = x * (3 + x); }")
        self.assertEqual(curta, longa)


class TestErros(unittest.TestCase):
    def _erro(self, fonte):
        with self.assertRaises(CompileError) as ctx:
            compilar(fonte)
        return ctx.exception

    def test_operador_separado_e_erro_sintatico(self):
        e = self._erro("{ int x;\n x + = 1; }")
        self.assertEqual((e.fase, e.linha), ("sintático", 2))

    def test_bool_nao_aceita_composta(self):
        e = self._erro("{ bool b;\n b += 1; }")
        self.assertEqual((e.fase, e.linha), ("semântico", 2))
        self.assertIn("tipos bool e int são incompatíveis", str(e))

    def test_lado_direito_bool(self):
        e = self._erro("{ int x;\n x += true; }")
        self.assertIn("tipos int e bool são incompatíveis", str(e))

    def test_variavel_nao_declarada(self):
        e = self._erro("{\n x += 1; }")
        self.assertEqual((e.fase, e.linha), ("semântico", 2))
        self.assertIn("variável x não declarada", str(e))


if __name__ == "__main__":
    unittest.main()
