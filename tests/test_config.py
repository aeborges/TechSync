# -*- coding: utf-8 -*-
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from techsync import config  # noqa: E402


class ComPasta(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp(prefix="tcfg_")
        self.addCleanup(shutil.rmtree, self.pasta, True)
        self.arquivo = os.path.join(self.pasta, "sub", "config.json")


class TestPadrao(unittest.TestCase):
    def test_nao_traz_dado_pessoal(self):
        cfg = config.padrao()
        self.assertEqual("", cfg["github"]["usuario"])
        self.assertEqual("", cfg["pasta_projetos"])
        self.assertEqual("", cfg["pasta_dropbox"])
        self.assertTrue(cfg["bloquear_envio_de_executaveis"])
        self.assertFalse(cfg["confiar_em_pastas_de_outro_usuario"])

    def test_cada_chamada_devolve_copia_nova(self):
        config.padrao()["ignorar_pastas"].append("x")
        self.assertNotIn("x", config.padrao()["ignorar_pastas"])

    def test_exemplo_do_repositorio_e_o_padrao(self):
        raiz = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        with open(os.path.join(raiz, "config.exemplo.json"), encoding="utf-8") as f:
            exemplo = json.load(f)
        self.assertEqual(sorted(config.padrao()), sorted(exemplo))
        config.normalizar(exemplo)


class TestCaminho(unittest.TestCase):
    def test_variavel_de_ambiente_manda(self):
        self.assertEqual("x.json", config.caminho_padrao({"TECHSYNC_CONFIG": "x.json"}, "win32"))

    def test_windows_usa_appdata(self):
        c = config.caminho_padrao({"APPDATA": "C:/U/Roaming"}, "win32")
        self.assertEqual(os.path.join("C:/U/Roaming", "TechSync", "config.json"), c)

    def test_linux_usa_config_do_usuario(self):
        c = config.caminho_padrao({"XDG_CONFIG_HOME": "/h/.config"}, "linux")
        self.assertEqual(os.path.join("/h/.config", "techsync", "config.json"), c)


class TestNormalizar(unittest.TestCase):
    def recusa(self, trecho, **dados):
        with self.assertRaises(config.ErroConfig) as c:
            config.normalizar(dados)
        self.assertIn(trecho, str(c.exception))

    def test_completa_o_que_falta(self):
        cfg = config.normalizar({"github": {"usuario": "fulano"}})
        self.assertEqual("https", cfg["github"]["protocolo"])
        self.assertEqual("sistema", cfg["tema"])

    def test_usuario_invalido(self):
        for ruim in ("a b", "-a", "a/b", "../x", "a" * 40):
            self.recusa("usuário", github={"usuario": ruim})

    def test_protocolo_invalido(self):
        self.recusa("protocolo", github={"protocolo": "ftp"})

    def test_tema_invalido(self):
        self.recusa("tema", tema="rosa")

    def test_destino_dos_clones_nao_sai_da_pasta(self):
        for ruim in ("../fora", "a/../../b", "C:/x", "/x", r"\\servidor\x"):
            self.recusa("destino_clones", destino_clones=ruim)

    def test_destino_com_caminho_completo_dentro_da_pasta_vira_subpasta(self):
        base = os.path.abspath("projetos")
        dentro = os.path.join(base, "TECHTERRA", "novos")
        cfg = dict(config.padrao(), pasta_projetos=base, destino_clones=dentro)
        self.assertEqual("TECHTERRA/novos", config.normalizar(cfg)["destino_clones"])
        cfg["destino_clones"] = base
        self.assertEqual("", config.normalizar(cfg)["destino_clones"])
        cfg["destino_clones"] = os.path.abspath("outra")
        with self.assertRaises(config.ErroConfig):
            config.normalizar(cfg)

    def test_tipo_errado(self):
        self.recusa("ignorar_pastas", ignorar_pastas="dist")
        self.recusa("pasta_projetos", pasta_projetos=3)
        self.recusa("github", github="x")
        self.recusa("bloquear_envio_de_executaveis", bloquear_envio_de_executaveis="não")

    def test_raiz_que_nao_e_objeto(self):
        with self.assertRaises(config.ErroConfig):
            config.normalizar([1])

    def test_versao_mais_nova_e_recusada(self):
        self.recusa("versão", versao=99)


class TestArquivo(ComPasta):
    def test_sem_arquivo_devolve_none(self):
        self.assertIsNone(config.carregar(self.arquivo))

    def test_salva_e_le_com_acento(self):
        cfg = config.padrao()
        cfg["pasta_projetos"] = "C:/Projetos/Área"
        config.salvar(cfg, self.arquivo)
        self.assertEqual(cfg, config.carregar(self.arquivo))
        self.assertEqual(["config.json"], os.listdir(os.path.dirname(self.arquivo)))

    def test_nao_grava_configuracao_invalida(self):
        cfg = config.padrao()
        cfg["tema"] = "rosa"
        with self.assertRaises(config.ErroConfig):
            config.salvar(cfg, self.arquivo)
        self.assertFalse(os.path.exists(self.arquivo))

    def test_json_quebrado_vira_erro_claro(self):
        os.makedirs(os.path.dirname(self.arquivo))
        with open(self.arquivo, "w") as f:
            f.write("{")
        with self.assertRaises(config.ErroConfig):
            config.carregar(self.arquivo)

    def test_aceita_arquivo_com_bom_do_bloco_de_notas(self):
        os.makedirs(os.path.dirname(self.arquivo))
        with open(self.arquivo, "w", encoding="utf-8-sig") as f:
            f.write('{"tema": "escuro"}')
        self.assertEqual("escuro", config.carregar(self.arquivo)["tema"])


class TestPendencias(ComPasta):
    def test_pede_a_pasta_dos_projetos(self):
        self.assertIn("pasta dos projetos", " ".join(config.pendencias(config.padrao())))

    def test_completa(self):
        cfg = config.padrao()
        cfg["pasta_projetos"] = self.pasta
        cfg["github"]["usuario"] = "fulano"
        self.assertEqual([], config.pendencias(cfg))

    def test_pasta_que_nao_existe(self):
        cfg = config.padrao()
        cfg["pasta_projetos"] = os.path.join(self.pasta, "nao")
        self.assertIn("não existe", " ".join(config.pendencias(cfg)))


if __name__ == "__main__":
    unittest.main()
