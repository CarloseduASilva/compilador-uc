"""Integração com o interpretador MEPA 5.0 (uc/mepa.py)."""
import unittest

from .util import rodar

LE_E_IMPRIME = "{ int n; int m; read(n); read(m); print(n); print(m); }"


class TestEntrada(unittest.TestCase):
    # O MEPA descarta o último caractere de cada linha lida (supõe um '\n').
    def test_entrada_sem_quebra_de_linha_final(self):
        self.assertEqual(rodar("{ int n; read(n); print(n); }", "21"), ["21"])

    def test_um_digito(self):
        self.assertEqual(rodar("{ int n; read(n); print(n); }", "7"), ["7"])

    def test_valores_na_mesma_linha(self):
        self.assertEqual(rodar(LE_E_IMPRIME, "30 50"), ["30", "50"])

    def test_valores_em_linhas_separadas(self):
        self.assertEqual(rodar(LE_E_IMPRIME, "30\n50\n"), ["30", "50"])

    def test_quebra_de_linha_windows(self):
        self.assertEqual(rodar(LE_E_IMPRIME, "30\r\n50\r\n"), ["30", "50"])


if __name__ == "__main__":
    unittest.main()
