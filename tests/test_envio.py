# -*- coding: utf-8 -*-
"""Envio (push) de commits já feitos, com repositórios reais e sem rede."""
import os
import sys
import unittest

from test_nucleo import ComRepos, escrever, git

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from techsync import nucleo  # noqa: E402


class ComEnvio(ComRepos):
    def commitar(self, nome, texto="x\n"):
        escrever(os.path.join(self.local, nome), texto)
        git(self.local, "add", "-f", nome)
        git(self.local, "commit", "-q", "-m", "muda " + nome)

    def na_origem(self):
        return nucleo.git(self.origem, "rev-parse", "main")[1]

    def cabeca(self):
        return nucleo.git(self.local, "rev-parse", "HEAD")[1]


class TestPrevia(ComEnvio):
    def test_lista_commits_e_arquivos(self):
        self.commitar("b.txt")
        self.commitar("pasta/memória.txt")
        p = nucleo.previa_de_envio(self.estado())
        self.assertEqual(["muda pasta/memória.txt", "muda b.txt"], [c[1] for c in p.commits])
        self.assertEqual(["b.txt", "pasta/memória.txt"], p.arquivos)
        self.assertEqual(self.cabeca(), p.cabeca)

    def test_aponta_executavel_mesmo_apagado_depois(self):
        self.commitar("dist/App.EXE")
        git(self.local, "rm", "-q", "dist/App.EXE")
        git(self.local, "commit", "-q", "-m", "tira")
        self.assertEqual(["dist/App.EXE"], nucleo.previa_de_envio(self.estado()).executaveis)

    def test_aponta_arquivos_com_cara_de_segredo(self):
        for nome in (".env", "chave.pem", "github-recovery-codes.txt", "cofre.kdbx", ".env.example", "env.py"):
            self.commitar(nome)
        suspeitos = nucleo.previa_de_envio(self.estado()).suspeitos
        self.assertEqual([".env", "chave.pem", "cofre.kdbx", "github-recovery-codes.txt"], suspeitos)


class TestEnviar(ComEnvio):
    def test_envia(self):
        self.commitar("b.txt")
        ok, msg = nucleo.enviar(self.estado())
        self.assertTrue(ok, msg)
        self.assertEqual(self.cabeca(), self.na_origem())

    def test_nada_para_enviar(self):
        self.assertEqual("nada para enviar", nucleo.motivo_para_nao_enviar(self.estado()))

    def test_nao_envia_quando_o_github_esta_a_frente(self):
        self.publicar("novo.txt", "n\n")
        self.commitar("b.txt")
        antes = self.na_origem()
        ok, msg = nucleo.enviar(self.estado())
        self.assertFalse(ok)
        self.assertIn("divergiu", msg)
        self.assertEqual(antes, self.na_origem())

    def test_confere_o_github_de_novo_antes_de_enviar(self):
        self.commitar("b.txt")
        velho = self.estado()
        self.publicar("novo.txt", "n\n")
        antes = self.na_origem()
        self.assertFalse(nucleo.enviar(velho)[0])
        self.assertEqual(antes, self.na_origem())

    def test_so_envia_o_que_foi_confirmado(self):
        self.commitar("b.txt")
        previa = nucleo.previa_de_envio(self.estado())
        self.commitar("depois.txt")
        ok, msg = nucleo.enviar(self.estado(), confirmado=previa.cabeca)
        self.assertFalse(ok)
        self.assertIn("mudou", msg)

    def test_recusa_executavel(self):
        self.commitar("App.exe")
        antes = self.na_origem()
        ok, msg = nucleo.enviar(self.estado())
        self.assertFalse(ok)
        self.assertIn("App.exe", msg)
        self.assertEqual(antes, self.na_origem())

    def test_executavel_passa_se_a_configuracao_liberar(self):
        self.commitar("App.exe")
        self.assertTrue(nucleo.enviar(self.estado(), bloquear_executaveis=False)[0])

    def test_alteracao_sem_commit_fica_so_aqui(self):
        self.commitar("b.txt")
        escrever(os.path.join(self.local, "a.txt"), "rascunho\n")
        self.assertTrue(nucleo.enviar(self.estado())[0])
        self.assertEqual("1", nucleo.git(self.origem, "show", "main:a.txt")[1])

    def test_envia_para_o_ramo_que_acompanha(self):
        git(self.local, "branch", "-m", "outro-nome")
        self.commitar("b.txt")
        ok, msg = nucleo.enviar(self.estado())
        self.assertTrue(ok, msg)
        self.assertEqual(self.cabeca(), self.na_origem())


if __name__ == "__main__":
    unittest.main()
