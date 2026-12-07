"""Opções de inspeção por fase (é o que aparece no vídeo)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from .util import EXEMPLOS, RAIZ, cli

SOMA_FOR = EXEMPLOS / "soma_for.uc"

BANNERS = ["1. ANÁLISE LÉXICA", "2. ANÁLISE SINTÁTICA", "3. ANÁLISE SEMÂNTICA",
           "4. GERAÇÃO DE CÓDIGO", "5. EXECUÇÃO NO MEPA"]


def _arquivo_temporario(teste, texto):
    d = tempfile.TemporaryDirectory()
    teste.addCleanup(d.cleanup)
    caminho = Path(d.name) / "prog.uc"
    caminho.write_text(texto, encoding="utf-8")
    return caminho


class TestOpcoes(unittest.TestCase):
    def test_tokens_mostra_for_e_composta(self):
        cod, out, _ = cli(SOMA_FOR, "--tokens")
        self.assertEqual(cod, 0)
        self.assertIn("FOR", out)
        self.assertIn("PLUS_ASSIGN", out)
        self.assertIn("linha 6", out)

    def test_arvore_for_mostra_as_tres_partes(self):
        cod, out, _ = cli(SOMA_FOR, "--arvore-for")
        self.assertEqual(cod, 0)
        self.assertTrue(out.startswith("stmt"))
        for parte in ("for_head", "for_init", "for_cond", "for_passo", "op_comp"):
            self.assertIn(parte, out)

    def test_arvore_inteira_tem_o_programa(self):
        cod, out, _ = cli(SOMA_FOR, "--arvore")
        self.assertEqual(cod, 0)
        self.assertTrue(out.startswith("program"))

    def test_tabela(self):
        cod, out, _ = cli(SOMA_FOR, "--tabela")
        self.assertEqual(cod, 0)
        self.assertRegex(out, r"soma\s+int\s+4\s+4\s+5, 7, 9")

    def test_run(self):
        cod, out, _ = cli(SOMA_FOR, "--run")
        self.assertEqual(cod, 0)
        self.assertEqual(out.splitlines()[0], "55")
        self.assertIn("instruções executadas pelo MEPA", out)

    def test_saida_em_arquivo(self):
        destino = _arquivo_temporario(self, "") .with_name("soma.mepa")
        cod, _, _ = cli(SOMA_FOR, "-o", destino)
        self.assertEqual(cod, 0)
        self.assertIn("DSVS L1", destino.read_text(encoding="utf-8"))

    def test_entrada_por_argumento(self):
        prog = _arquivo_temporario(self, "{ int n; read(n); n *= 2; print(n); }")
        cod, out, _ = cli(prog, "--run", "--entrada", "21")
        self.assertEqual((cod, out.splitlines()[0]), (0, "42"))

    def test_programa_sem_read_nao_espera_stdin(self):
        # stdin é um pipe aberto (como num script): não pode bloquear
        proc = subprocess.Popen([sys.executable, str(RAIZ / "uc.py"), str(SOMA_FOR), "--run"],
                                cwd=RAIZ, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE)
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            self.fail("uc.py --run ficou esperando a entrada padrão")
        finally:
            proc.stdin.close()
            proc.stdout.close()
            proc.stderr.close()
        self.assertEqual(proc.returncode, 0)

    def test_arquivo_inexistente(self):
        cod, _, err = cli("nao_existe.uc")
        self.assertEqual(cod, 1)
        self.assertIn("erro ao abrir", err)


class TestFases(unittest.TestCase):
    def test_sucesso_mostra_as_cinco_fases_em_ordem(self):
        cod, out, _ = cli(SOMA_FOR, "--fases")
        self.assertEqual(cod, 0)
        posicoes = [out.index(b) for b in BANNERS]
        self.assertEqual(posicoes, sorted(posicoes))
        self.assertIn("for_head", out)
        self.assertIn("DSVS L1", out)
        self.assertIn("\n55\n", out)

    def test_erro_semantico_para_na_fase_3(self):
        prog = _arquivo_temporario(self, "{\n  int i;\n  for (i = 0; i; i += 1) ;\n}\n")
        cod, out, err = cli(prog, "--fases")
        self.assertEqual(cod, 1)
        self.assertIn(BANNERS[0], out)
        self.assertIn(BANNERS[2], out)
        self.assertNotIn(BANNERS[3], out)
        self.assertIn("linha 3: erro semântico: a expressão não tem valor booleano", err)

    def test_erro_sintatico_para_na_fase_2(self):
        prog = _arquivo_temporario(self, "{\n  int i;\n  for (i = 0, i < 3; i += 1) ;\n}\n")
        cod, out, err = cli(prog, "--fases")
        self.assertEqual(cod, 1)
        self.assertIn(BANNERS[1], out)
        self.assertNotIn(BANNERS[2], out)
        self.assertIn("linha 3: erro sintático", err)

    def test_erro_lexico_para_na_fase_1(self):
        prog = _arquivo_temporario(self, "{ int i; i = 1 @ 2; }")
        cod, out, err = cli(prog, "--fases")
        self.assertEqual(cod, 1)
        self.assertIn(BANNERS[0], out)
        self.assertNotIn(BANNERS[1], out)
        self.assertIn("erro léxico", err)


class TestCodificacao(unittest.TestCase):
    def test_console_cp1252_nao_quebra(self):
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        cod, out, _ = cli(SOMA_FOR, "--fases", env=env)
        self.assertEqual(cod, 0)
        self.assertIn("55", out)


if __name__ == "__main__":
    unittest.main()
