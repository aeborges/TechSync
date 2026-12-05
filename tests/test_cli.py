# -*- coding: utf-8 -*-
"""Os comandos de terminal usando uma configuração temporária, sem rede."""
import os
import subprocess
import sys
import unittest

from test_nucleo import ComRepos

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from techsync import config  # noqa: E402

PROGRAMA = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


class TestComandos(ComRepos):
    def setUp(self):
        super().setUp()
        self.arquivo = os.path.join(self.raiz, "cfg", "config.json")

    def rodar(self, script, *args):
        env = dict(os.environ, TECHSYNC_CONFIG=self.arquivo, PYTHONIOENCODING="utf-8")
        return subprocess.run([sys.executable, os.path.join(PROGRAMA, script), *args], env=env,
                              capture_output=True, text=True, encoding="utf-8")

    def configurar(self):
        cfg = config.padrao()
        cfg["pasta_projetos"] = os.path.join(self.raiz, "pc")
        config.salvar(cfg, self.arquivo)

    def test_sem_configuracao_explica_o_que_fazer(self):
        p = self.rodar("verificar.py", "--sem-rede")
        self.assertNotEqual(0, p.returncode)
        self.assertIn("configur", p.stdout + p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_verificar_salva_o_relatorio_junto_da_configuracao(self):
        self.configurar()
        p = self.rodar("verificar.py", "--sem-rede")
        self.assertEqual(0, p.returncode, p.stderr)
        self.assertEqual(1, len(os.listdir(os.path.join(self.raiz, "cfg", "relatorios"))))

    def test_sincronizar_so_altera_com_aplicar(self):
        self.configurar()
        self.publicar("b.txt", "2\n")
        novo = os.path.join(self.local, "b.txt")
        self.assertIn("avançaria", self.rodar("sincronizar.py").stdout)
        self.assertFalse(os.path.exists(novo))
        self.rodar("sincronizar.py", "--aplicar")
        self.assertTrue(os.path.exists(novo))


if __name__ == "__main__":
    unittest.main()
