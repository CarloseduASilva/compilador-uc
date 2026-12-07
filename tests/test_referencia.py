"""O MVP dos 13 válidos coincide com o do compilador de referência (uc-compilador.jar),
a menos de indentação, comentários, posição dos rótulos e CONV."""
import io
import unittest

import ply.yacc as yacc

from uc import sintatico

from .util import REFERENCIA, VALIDOS, compilar_arquivo, ler, normalizar


class TestReferencia(unittest.TestCase):
    def test_mesmo_codigo_que_a_referencia(self):
        for arq in sorted(VALIDOS.glob("*.uc")):
            with self.subTest(arq.stem):
                nosso = normalizar(compilar_arquivo(arq).codigo)
                deles = normalizar(ler(REFERENCIA / f"{arq.stem}.mepa").splitlines())
                self.assertEqual(nosso, deles)


class TestGramatica(unittest.TestCase):
    def test_gramatica_sem_conflitos(self):
        import warnings
        warnings.simplefilter("ignore", ResourceWarning)  # o PLY não fecha o parser.out
        # Com debug=False o PLY não relata conflitos; aqui eles são capturados.
        log = io.StringIO()
        sintatico.construir_parser(debug=True, debugfile="parser.out",
                                   outputdir=_tmp(), errorlog=yacc.PlyLogger(log))
        self.assertNotIn("conflict", log.getvalue())


def _tmp():
    import tempfile
    return tempfile.mkdtemp()


if __name__ == "__main__":
    unittest.main()
