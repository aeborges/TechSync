# -*- coding: utf-8 -*-
"""O Git é chamado de forma segura para pastas que o programa não conhece."""
import os
import subprocess
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from techsync import nucleo  # noqa: E402


class TestComando(unittest.TestCase):
    def comando(self):
        pronto = subprocess.CompletedProcess([], 0, "", "")
        with mock.patch.object(nucleo.subprocess, "run", return_value=pronto) as run:
            nucleo.git(".", "status")
        return run.call_args

    def test_por_padrao_respeita_a_protecao_de_dono_do_git(self):
        self.addCleanup(nucleo.confiar_em_outros_donos, False)
        nucleo.confiar_em_outros_donos(False)
        self.assertNotIn("safe.directory=*", self.comando().args[0])

    def test_so_confia_quando_a_configuracao_pede(self):
        self.addCleanup(nucleo.confiar_em_outros_donos, False)
        nucleo.confiar_em_outros_donos(True)
        self.assertIn("safe.directory=*", self.comando().args[0])

    def test_nao_executa_monitor_definido_pelo_repositorio(self):
        self.assertIn("core.fsmonitor=false", self.comando().args[0])

    def test_nunca_espera_o_teclado(self):
        opcoes = self.comando().kwargs
        self.assertEqual("0", opcoes["env"]["GIT_TERMINAL_PROMPT"])
        self.assertEqual(subprocess.DEVNULL, opcoes["stdin"])


if __name__ == "__main__":
    unittest.main()
