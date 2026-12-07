"""Sprint 1 — conformidade: 13 programas válidos e 7 de erro do corpus."""
import unittest

from uc.erros import CompileError
from uc.mepa import executar
from uc.sintatico import compilar

from .util import COM_FLOAT, ERROS, VALIDOS, cli, compilar_arquivo, ler, rodar

SAIDAS = {
    "print_int": ["5"],
    "array_1d": ["7"],
    "array_2d": ["9"],
    "record_basic": ["10"],
    "bool_expr": ["1"],
    "assign_int": [],
    "do_while": [],
    "empty": [],
    "pointer_basic": [],
}

ERROS_ESPERADOS = {
    "break_outside_loop": ("semântico", 3, "break fora de um laço"),
    "comentario_nao_fechado": ("léxico", 2, "comentário não fechado"),
    "expoente_sem_digitos": ("léxico", 3, "expoente sem dígitos"),
    "redeclared_var": ("semântico", 3, "variável redeclarada x"),
    "tokens_after_block": ("sintático", 3, "token inesperado após o fim do programa"),
    "type_mismatch": ("semântico", 3, "tipos int e bool são incompatíveis"),
    "undeclared_var": ("semântico", 3, "variável y não declarada"),
}


class TestCorpus(unittest.TestCase):
    def test_sao_13_validos_e_7_erros(self):
        self.assertEqual(len(list(VALIDOS.glob("*.uc"))), 13)
        self.assertEqual(len(list(ERROS.glob("*.uc"))), 7)

    def test_validos_compilam(self):
        for arq in sorted(VALIDOS.glob("*.uc")):
            with self.subTest(arq.stem):
                codigo = compilar_arquivo(arq).codigo
                self.assertEqual(codigo[0], "INPP")
                self.assertEqual(codigo[-1], "FIM")
                for linha in codigo:
                    op = linha.split(":")[-1].split()[0] if linha.split(":")[-1].split() else ""
                    if op in ("CRVL", "ARMZ", "CREN", "CRVI", "ARMI"):
                        self.assertIn(",", linha)

    def test_validos_executam_no_mepa(self):
        for arq in sorted(VALIDOS.glob("*.uc")):
            if arq.stem in COM_FLOAT:
                continue
            with self.subTest(arq.stem):
                self.assertEqual(rodar(ler(arq)), SAIDAS[arq.stem])

    def test_float_e_limitacao_do_mepa(self):
        # O MEPA 5.0 só aceita constantes inteiras: CRCT 1.5 é rejeitado.
        exe = executar(compilar_arquivo(VALIDOS / "real_expr.uc").codigo)
        self.assertIsNotNone(exe.erro)

    def test_erros_rejeitados(self):
        for nome, (fase, linha, trecho) in ERROS_ESPERADOS.items():
            with self.subTest(nome):
                with self.assertRaises(CompileError) as ctx:
                    compilar_arquivo(ERROS / f"{nome}.uc")
                e = ctx.exception
                self.assertEqual(e.fase, fase)
                self.assertEqual(e.linha, linha)
                self.assertIn(trecho, str(e))

    def test_estado_nao_vaza_entre_compilacoes(self):
        fonte = "{ int i; i = 0; while (i < 3) { if (i == 1) break; i = i + 1; } }"
        primeira = compilar(fonte).codigo
        with self.assertRaises(CompileError):
            compilar("{ int i; while (i < 3) { if (true) { x = 1; } } }")
        self.assertEqual(compilar(fonte).codigo, primeira)
        self.assertTrue(any(l.startswith("L1:") for l in primeira))

    def test_escrita_indireta_depois_de_bloco_aninhado(self):
        # A referência usa offset relativo do temp e sobrescreveria a[0] aqui.
        self.assertEqual(rodar("{ int[3] a; a[0] = 5; { } a[1] = 7; print(a[0]); print(a[1]); }"),
                         ["5", "7"])

    def test_cli_erro_codigo_de_saida(self):
        cod, out, err = cli(ERROS / "undeclared_var.uc")
        self.assertEqual(cod, 1)
        self.assertTrue(err.startswith("linha 3: erro semântico: variável y não declarada"), err)


if __name__ == "__main__":
    unittest.main()
