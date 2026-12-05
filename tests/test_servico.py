# -*- coding: utf-8 -*-
"""O que a janela mostra e faz, sem a janela."""
import os
import subprocess
import sys
import unittest

from test_nucleo import ComRepos, escrever, git

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from techsync import config, github, nucleo, servico  # noqa: E402


def estado(**campos):
    base = {"remoto": "git@github.com:ana/App.git", "ramo": "main", "acompanha": "origin/main"}
    base.update(campos)
    return nucleo.Estado("C:/p/App", **base)


class TestClassificar(unittest.TestCase):
    def confere(self, situacao, trecho="", **campos):
        obtida, detalhe = servico.classificar(estado(**campos))
        self.assertEqual(situacao, obtida, detalhe)
        self.assertIn(trecho, detalhe)

    def test_situacoes(self):
        self.confere("em_dia")
        self.confere("atrasado", "2 commit", atras=2)
        self.confere("a_enviar", "1 commit", a_frente=1)
        self.confere("alteracoes", "1 sem commit", modificados=["a"])
        self.confere("alteracoes", "2 novo", novos=["a", "b"])
        self.confere("alteracoes", "outro ramo", fora_do_remoto=3)
        self.confere("sem_github", remoto="", acompanha="")

    def test_problemas_vem_primeiro(self):
        self.confere("problema", "divergiu", atras=1, a_frente=1)
        self.confere("problema", "conflito", conflitos=["x"], atras=1)
        self.confere("problema", "trava", travas=["index.lock"])
        self.confere("problema", "GitHub", erro_rede="x")
        self.confere("problema", "erro", erro="quebrou")

    def test_atrasado_com_alteracoes_avisa_que_nao_sera_atualizado(self):
        self.confere("atrasado", "não será atualizado", atras=1, modificados=["a"])


class TestVerificarEAgir(ComRepos):
    def cfg(self):
        cfg = config.padrao()
        cfg["pasta_projetos"] = os.path.join(self.raiz, "pc")
        return cfg

    def consulta(self, *nomes):
        return lambda cfg: github.Consulta("ana", "login", [github.Repo("ana", n) for n in nomes])

    def verificar(self, *nomes, **kw):
        return servico.verificar(self.cfg(), listar=self.consulta(*nomes), **kw)

    def test_junta_pastas_e_repositorios_nao_clonados(self):
        r = self.verificar("Outro")
        self.assertEqual({"App": "em_dia", "Outro": "nao_clonado"}, {i.nome: i.situacao for i in r.itens})
        self.assertEqual({"em_dia": 1, "nao_clonado": 1}, {k: v for k, v in r.contagem().items() if v})

    def test_falha_no_github_nao_impede_ver_as_pastas(self):
        def quebra(cfg):
            raise github.ErroGitHub("sem login")
        r = servico.verificar(self.cfg(), listar=quebra)
        self.assertEqual((1, "sem login"), (len(r.itens), r.aviso))

    def test_informa_o_andamento(self):
        passos = []
        self.verificar(progresso=lambda feito, total: passos.append((feito, total)))
        self.assertEqual((1, 1), passos[-1])

    def test_atualizar(self):
        self.publicar("b.txt", "2\n")
        r = self.verificar()
        feitos = servico.atualizar(r.itens)
        self.assertEqual([("App", True)], [(f.nome, f.ok) for f in feitos])
        self.assertTrue(os.path.isfile(os.path.join(self.local, "b.txt")))

    def test_atualizar_confere_de_novo_antes_de_mexer(self):
        self.publicar("b.txt", "2\n")
        r = self.verificar()
        escrever(os.path.join(self.local, "a.txt"), "mexi depois de verificar\n")
        feito = servico.atualizar(r.itens)[0]
        self.assertFalse(feito.ok)
        self.assertIn("sem commit", feito.mensagem)

    def test_previa_e_envio(self):
        escrever(os.path.join(self.local, "c.txt"), "3\n")
        git(self.local, "add", "c.txt")
        git(self.local, "commit", "-q", "-m", "c")
        r = self.verificar()
        (item, previa), = servico.previas(r.itens)
        self.assertEqual(["c.txt"], previa.arquivos)
        feito, = servico.enviar(self.cfg(), [(item, previa)])
        self.assertTrue(feito.ok, feito.mensagem)

    def test_clonar(self):
        repo = github.Repo("ana", "Novo")
        repo.url_clone = lambda protocolo: self.origem
        item = servico.Item("Novo", "nao_clonado", "", repo=repo)
        feito, = servico.clonar(self.cfg(), [item])
        self.assertTrue(feito.ok, feito.mensagem)

    def test_acoes_ignoram_itens_que_nao_se_aplicam(self):
        r = self.verificar("Outro")
        self.assertEqual([], servico.atualizar(r.itens))
        self.assertEqual([], servico.previas(r.itens))

    def test_relatorio(self):
        texto = servico.relatorio_em_texto(self.cfg(), self.verificar("Outro"))
        self.assertIn("ana/Outro", texto)


if __name__ == "__main__":
    unittest.main()
