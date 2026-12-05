# -*- coding: utf-8 -*-
"""O crédito do autor acompanha o código, a janela "Sobre" e o executável."""
import os
import sys
import unittest
from unittest import mock

RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, RAIZ)

import techsync  # noqa: E402
from techsync.gui import janela  # noqa: E402


def ler(nome):
    with open(os.path.join(RAIZ, nome), encoding="utf-8") as f:
        return f.read()


class TestCreditos(unittest.TestCase):
    def test_notice_traz_o_autor(self):
        self.assertIn(f"Copyright 2026 {techsync.__autor__}", ler("NOTICE"))

    def test_manual_explica_que_o_credito_deve_ser_mantido(self):
        manual = ler("README.md")
        self.assertIn(techsync.__autor__, manual)
        self.assertIn("(NOTICE)", manual)

    def test_sobre_mostra_o_autor(self):
        with mock.patch.object(janela.messagebox, "showinfo") as aviso:
            janela.Janela.sobre(mock.Mock(arquivo="x.json", raiz=None))
        self.assertIn(techsync.__autor__, aviso.call_args.args[1])

    def test_executavel_leva_a_licenca_e_o_credito(self):
        script = ler("gerar_exe.bat")
        for nome in ("LICENSE", "NOTICE"):
            self.assertIn(f'--add-data "{nome};."', script)


if __name__ == "__main__":
    unittest.main()
