# -*- coding: utf-8 -*-
"""Tema, ícone e identificação na barra de tarefas."""
import os
import struct
import sys
import unittest
from unittest import mock

RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, RAIZ)

from techsync.gui import estilo  # noqa: E402


class TestArquivos(unittest.TestCase):
    def test_icone_tem_os_tamanhos_do_windows(self):
        with open(estilo.ICONE_APP, "rb") as f:
            dados = f.read()
        quantos = struct.unpack("<H", dados[4:6])[0]
        larguras = {dados[6 + 16 * i] or 256 for i in range(quantos)}
        self.assertTrue({16, 32, 48, 256} <= larguras, larguras)

    def test_logo_do_cabecalho_existe(self):
        self.assertTrue(os.path.isfile(estilo.LOGO))


class TestTema(unittest.TestCase):
    def test_claro_e_escuro_tem_as_mesmas_cores(self):
        self.assertEqual(sorted(estilo.CLARO), sorted(estilo.ESCURO))

    def test_sistema_segue_o_windows(self):
        self.assertIs(estilo.ESCURO, estilo.paleta("sistema", sistema_escuro=lambda: True))
        self.assertIs(estilo.CLARO, estilo.paleta("sistema", sistema_escuro=lambda: False))
        self.assertIs(estilo.ESCURO, estilo.paleta("escuro", sistema_escuro=lambda: False))

    def test_texto_legivel_nos_dois_temas(self):
        def luz(cor):
            canais = [int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canais)
            return 0.2126 * r + 0.7152 * g + 0.0722 * b

        for p in (estilo.CLARO, estilo.ESCURO):
            for frente, fundo in (("texto", "cartao"), ("texto", "fundo"), ("mudo", "cartao"),
                                  ("sobre_destaque", "destaque"), ("alerta", "cartao"),
                                  ("erro", "cartao"), ("sucesso", "cartao"), ("info", "cartao")):
                a, b = sorted((luz(p[frente]), luz(p[fundo])), reverse=True)
                self.assertGreaterEqual((a + 0.05) / (b + 0.05), 4.5, f"{frente} sobre {fundo}: {p[frente]}")


class TestBarraDeTarefas(unittest.TestCase):
    def chamar(self, congelado):
        windll = mock.MagicMock()
        with mock.patch.object(estilo.sys, "platform", "win32"), \
                mock.patch.object(estilo.sys, "frozen", congelado, create=True), \
                mock.patch("ctypes.windll", windll, create=True):
            estilo.identificar_no_windows()
        return windll.shell32.SetCurrentProcessExplicitAppUserModelID

    def test_pelo_python_usa_identificacao_propria(self):
        self.chamar(False).assert_called_once_with("TechSync.App")

    def test_no_executavel_nao_mexe(self):
        self.chamar(True).assert_not_called()


class TestTclHerdado(unittest.TestCase):
    def test_remove_so_o_que_aponta_para_pasta_temporaria_de_outro_programa(self):
        env = {"TCL_LIBRARY": r"C:\Temp\_MEI123\_tcl_data", "TK_LIBRARY": r"C:\Python\tk", "OUTRA": "1"}
        estilo.limpar_tcl_herdado(env, congelado=False)
        self.assertEqual({"TK_LIBRARY": r"C:\Python\tk", "OUTRA": "1"}, env)

    def test_executavel_mantem_o_seu(self):
        env = {"TCL_LIBRARY": r"C:\Temp\_MEI9\_tcl_data"}
        estilo.limpar_tcl_herdado(env, congelado=True)
        self.assertEqual(1, len(env))


if __name__ == "__main__":
    unittest.main()
