# -*- coding: utf-8 -*-
"""Lista de repositórios (com e sem login) e clonagem, sem acessar a rede."""
import io
import json
import os
import subprocess
import sys
import unittest
import urllib.error

from test_nucleo import ComRepos

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from techsync import config, github, nucleo  # noqa: E402


def cfg_com(usuario="", **extras):
    cfg = config.padrao()
    cfg["github"]["usuario"] = usuario
    cfg.update(extras)
    return cfg


def do_gh(nome, dono="ana", **extras):
    return dict({"name": nome, "owner": {"login": dono}, "isPrivate": False, "isArchived": False,
                 "pushedAt": "2026-01-02T00:00:00Z"}, **extras)


def da_api(nome, dono="ana", **extras):
    return dict({"name": nome, "owner": {"login": dono}, "private": False, "archived": False,
                 "pushed_at": "2026-01-02T00:00:00Z"}, **extras)


class FalsoGh:
    def __init__(self, login="ana", repos=(), instalado=True):
        self.login, self.repos, self.instalado, self.chamadas = login, list(repos), instalado, []

    def __call__(self, comando, **kw):
        self.chamadas.append(comando)
        if not self.instalado:
            raise FileNotFoundError
        if comando[1] == "api":
            return subprocess.CompletedProcess(comando, 0 if self.login else 1, self.login + "\n", "")
        return subprocess.CompletedProcess(comando, 0, json.dumps(self.repos), "")


class FalsaApi:
    def __init__(self, *paginas, erro=None):
        self.paginas, self.erro, self.urls = list(paginas), erro, []

    def __call__(self, pedido, timeout=None):
        self.urls.append(pedido.full_url)
        if self.erro:
            raise self.erro
        return io.BytesIO(json.dumps(self.paginas.pop(0) if self.paginas else []).encode())


SEM_GH = FalsoGh(instalado=False)


class TestListarComLogin(unittest.TestCase):
    def test_usa_a_conta_logada_quando_nao_ha_usuario(self):
        r = github.listar(cfg_com(), rodar=FalsoGh(repos=[do_gh("App", isPrivate=True)]))
        self.assertEqual(("ana", "login"), (r.usuario, r.modo))
        self.assertEqual(["ana/App"], [x.completo for x in r.repos])

    def test_outro_usuario_so_mostra_o_publico(self):
        r = github.listar(cfg_com("beto"), rodar=FalsoGh(repos=[do_gh("X", "beto")]))
        self.assertEqual(("beto", "publico"), (r.usuario, r.modo))

    def test_arquivados_e_ignorados_ficam_de_fora(self):
        gh = FalsoGh(repos=[do_gh("a"), do_gh("velho", isArchived=True), do_gh("Teste")])
        r = github.listar(cfg_com(ignorar_repositorios=["teste"]), rodar=gh)
        self.assertEqual(["a"], [x.nome for x in r.repos])

    def test_arquivados_entram_se_pedido(self):
        cfg = cfg_com()
        cfg["github"]["incluir_arquivados"] = True
        r = github.listar(cfg, rodar=FalsoGh(repos=[do_gh("velho", isArchived=True)]))
        self.assertEqual(1, len(r.repos))


class TestListarSemLogin(unittest.TestCase):
    def test_sem_gh_e_sem_usuario_explica(self):
        with self.assertRaises(github.ErroGitHub) as c:
            github.listar(cfg_com(), rodar=SEM_GH)
        self.assertIn("usuário", str(c.exception))

    def test_api_publica_com_paginas(self):
        api = FalsaApi([da_api(f"r{i}") for i in range(100)], [da_api("fim")])
        r = github.listar(cfg_com("ana"), rodar=SEM_GH, abrir=api)
        self.assertEqual((101, "publico"), (len(r.repos), r.modo))
        self.assertIn("page=2", api.urls[1])
        self.assertTrue(all(u.startswith("https://api.github.com/users/ana/repos?") for u in api.urls))

    def test_usuario_inexistente(self):
        erro = urllib.error.HTTPError("u", 404, "x", {}, None)
        with self.assertRaises(github.ErroGitHub) as c:
            github.listar(cfg_com("ana"), rodar=SEM_GH, abrir=FalsaApi(erro=erro))
        self.assertIn("não encontrado", str(c.exception))

    def test_limite_de_consultas(self):
        erro = urllib.error.HTTPError("u", 403, "x", {}, None)
        with self.assertRaises(github.ErroGitHub) as c:
            github.listar(cfg_com("ana"), rodar=SEM_GH, abrir=FalsaApi(erro=erro))
        self.assertIn("limite", str(c.exception))

    def test_sem_rede(self):
        with self.assertRaises(github.ErroGitHub) as c:
            github.listar(cfg_com("ana"), rodar=SEM_GH, abrir=FalsaApi(erro=urllib.error.URLError("x")))
        self.assertIn("rede", str(c.exception))


class TestNomesPerigosos(unittest.TestCase):
    def test_nomes_recusados(self):
        for ruim in ("", ".", "..", "a/b", "a\\b", "-x", "CON", "nul.txt", "x.", ".git", ".GIT", "a b", "x" * 101):
            self.assertFalse(github.nome_valido(ruim), ruim)

    def test_nomes_aceitos(self):
        for bom in ("App", "meu-app_2.0", ".github"):
            self.assertTrue(github.nome_valido(bom), bom)

    def test_resposta_com_nome_perigoso_e_descartada_e_avisada(self):
        r = github.listar(cfg_com(), rodar=FalsoGh(repos=[do_gh(".."), do_gh("ok"), do_gh("a", "../x")]))
        self.assertEqual(["ok"], [x.nome for x in r.repos])
        self.assertIn("2", r.aviso)

    def test_endereco_e_montado_pelo_programa(self):
        repo = github.Repo("ana", "App")
        self.assertEqual("https://github.com/ana/App.git", repo.url_clone("https"))
        self.assertEqual("git@github.com:ana/App.git", repo.url_clone("ssh"))
        self.assertEqual("https://github.com/ana/App", repo.url_web)


class TestChave(unittest.TestCase):
    def test_formas_de_endereco(self):
        for url in ("git@github.com:Ana/App.git", "https://github.com/ana/app",
                    "ssh://git@github.com/ana/App.git", "https://ana@github.com/ana/app.git/"):
            self.assertEqual("ana/app", github.chave(url), url)

    def test_outro_servidor_nao_conta(self):
        for url in ("https://gitlab.com/ana/app", "https://github.com.mau.example/ana/app", "C:/x/app.git", ""):
            self.assertEqual("", github.chave(url), url)

    def test_nao_clonados_compara_dono_e_nome(self):
        estados = [nucleo.Estado("x", remoto="git@github.com:ana/App.git")]
        repos = [github.Repo("ana", "app"), github.Repo("beto", "App")]
        self.assertEqual(["beto/App"], [r.completo for r in github.nao_clonados(repos, estados)])


class TestClonar(ComRepos):
    def cfg(self, destino=""):
        return cfg_com(pasta_projetos=os.path.join(self.raiz, "pc"), destino_clones=destino)

    def repo(self, nome="Novo"):
        repo = github.Repo("ana", nome)
        repo.url_clone = lambda protocolo: self.origem
        return repo

    def test_clona_na_subpasta_escolhida(self):
        ok, msg = github.clonar(self.cfg("grupo"), self.repo())
        self.assertTrue(ok, msg)
        self.assertTrue(os.path.isfile(os.path.join(self.raiz, "pc", "grupo", "Novo", "a.txt")))

    def test_pasta_dos_projetos_escrita_de_forma_relativa(self):
        cfg = self.cfg()
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.raiz)
        cfg["pasta_projetos"] = "pc"
        ok, msg = github.clonar(cfg, self.repo())
        self.assertTrue(ok, msg)
        self.assertTrue(os.path.isfile(os.path.join(self.raiz, "pc", "Novo", "a.txt")))

    def test_nao_clona_por_cima(self):
        ok, msg = github.clonar(self.cfg(), self.repo("App"))
        self.assertFalse(ok)
        self.assertIn("já existe", msg)

    def test_recusa_nome_perigoso(self):
        ok, msg = github.clonar(self.cfg(), self.repo(".."))
        self.assertFalse(ok)
        self.assertIn("nome", msg)


if __name__ == "__main__":
    unittest.main()
