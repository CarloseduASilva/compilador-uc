"""Os programas de exemplos/ (os mesmos usados no vídeo) dão o resultado esperado."""
import unittest

from uc.erros import CompileError
from uc.sintatico import compilar

from .util import EXEMPLOS, ler, rodar

PRIMOS_50 = ["2", "3", "5", "7", "11", "13", "17", "19", "23", "29", "31", "37", "41", "43", "47"]

EXECUCOES = [
    ("soma_for.uc", "", ["55"]),
    ("soma_while.uc", "", ["55"]),
    ("crivo.uc", "30", PRIMOS_50[:10]),
    ("crivo.uc", "50", PRIMOS_50),
    ("crivo.uc", "2", []),
    ("tabuada.uc", "7", [str(7 * k) for k in range(1, 11)]),
    ("for_break.uc", "91", ["7"]),
    ("for_break.uc", "13", ["13"]),
    ("compostas.uc", "", ["15", "12", "24", "4", "21", "42", "104"]),
]

ERROS = {
    "for_condicao_int.uc": ("semântico", 4, "a expressão não tem valor booleano"),
    "for_virgula.uc": ("sintático", 4, "token inesperado ','"),
    "composta_bool.uc": ("semântico", 5, "tipos bool e int são incompatíveis"),
    "passo_nao_declarado.uc": ("semântico", 4, "variável k não declarada"),
}


class TestExemplos(unittest.TestCase):
    def test_execucoes(self):
        for nome, entrada, esperado in EXECUCOES:
            with self.subTest(nome, entrada=entrada):
                self.assertEqual(rodar(ler(EXEMPLOS / nome), entrada), esperado)

    def test_todo_exemplo_valido_esta_coberto(self):
        cobertos = {nome for nome, _, _ in EXECUCOES}
        self.assertEqual({c.name for c in EXEMPLOS.glob("*.uc")}, cobertos)

    def test_exemplos_de_erro(self):
        self.assertEqual({c.name for c in (EXEMPLOS / "erros").glob("*.uc")}, set(ERROS))
        for nome, (fase, linha, trecho) in ERROS.items():
            with self.subTest(nome):
                with self.assertRaises(CompileError) as ctx:
                    compilar(ler(EXEMPLOS / "erros" / nome))
                self.assertEqual((ctx.exception.fase, ctx.exception.linha), (fase, linha))
                self.assertIn(trecho, str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
