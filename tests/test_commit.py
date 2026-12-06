# -*- coding: utf-8 -*-
"""Commit só dos arquivos escolhidos, com repositórios reais."""
import os
import sys
import unittest

from test_nucleo import ComRepos, escrever, git

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from techsync import nucleo  # noqa: E402


class ComCommit(ComRepos):
    def setUp(self):
        super().setUp()
        git(self.local, "config", "user.name", "Ana Teste")
        git(self.local, "config", "user.email", "ana@exemplo.invalid")

    def mexer(self, nome, texto="mudou\n"):
        escrever(os.path.join(self.local, nome), texto)

    def lista(self):
        return {a.caminho: a for a in nucleo.alteracoes(self.local)}

    def commitar(self, *nomes, mensagem="ajuste", **kw):
        lista = self.lista()
        return nucleo.commitar(self.local, [lista[n] for n in nomes], mensagem, **kw)

    def no_ultimo(self):
        saida = nucleo.git(self.local, "show", "--name-only", "--no-renames", "--format=", "HEAD")[1]
        return sorted(saida.split("\n"))

    def total(self):
        return int(nucleo.git(self.local, "rev-list", "--count", "HEAD")[1])


class TestAlteracoes(ComCommit):
    def test_tipos(self):
        self.publicar("b.txt", "b\n")
        git(self.local, "pull", "-q")
        self.mexer("a.txt")
        os.remove(os.path.join(self.local, "b.txt"))
        self.mexer("pasta/memória 1.txt")
        self.assertEqual({"a.txt": "modificado", "b.txt": "apagado", "pasta/memória 1.txt": "novo"},
                         {n: a.tipo for n, a in self.lista().items()})

    def test_so_o_que_ja_e_versionado_vem_marcado(self):
        self.mexer("a.txt")
        self.mexer("novo.txt")
        lista = self.lista()
        self.assertTrue(lista["a.txt"].marcado)
        self.assertFalse(lista["novo.txt"].marcado)

    def test_segredo_e_executavel_nunca_vem_marcados(self):
        for nome in (".env", "App.exe"):
            self.mexer(nome)
            git(self.local, "add", "-f", nome)
        lista = self.lista()
        self.assertEqual((False, True), (lista[".env"].marcado, lista[".env"].suspeito))
        self.assertEqual((False, True), (lista["App.exe"].marcado, lista["App.exe"].executavel))

    def test_repositorio_dentro_do_projeto_nao_pode_ser_marcado(self):
        dentro = os.path.join(self.local, "outro")
        os.makedirs(dentro)
        git(dentro, "init", "-q")
        self.mexer("outro/x.txt")
        self.assertIn("outro repositório", self.lista()["outro/"].bloqueio)


class TestDiferenca(ComCommit):
    def test_versionado_mostra_linhas_que_sairam_e_entraram(self):
        self.mexer("a.txt", "2\n")
        texto = nucleo.diferenca(self.local, self.lista()["a.txt"])
        self.assertIn("-1", texto)
        self.assertIn("+2", texto)

    def test_novo_mostra_o_conteudo(self):
        self.mexer("n.txt", "linha nova\n")
        self.assertIn("+linha nova", nucleo.diferenca(self.local, self.lista()["n.txt"]))

    def test_binario_nao_e_despejado(self):
        with open(os.path.join(self.local, "img.bin"), "wb") as f:
            f.write(b"\x00\x01" * 100)
        self.assertIn("binário", nucleo.diferenca(self.local, self.lista()["img.bin"]))


class TestCommitar(ComCommit):
    def test_vai_so_o_que_foi_escolhido(self):
        self.mexer("a.txt")
        self.mexer("sim.txt")
        self.mexer("nao.txt")
        ok, msg = self.commitar("a.txt", "sim.txt")
        self.assertTrue(ok, msg)
        self.assertEqual(["a.txt", "sim.txt"], self.no_ultimo())
        self.assertEqual(["nao.txt"], self.estado(buscar=False).novos)

    def test_o_que_ja_estava_preparado_e_nao_foi_escolhido_fica(self):
        self.mexer("a.txt")
        self.mexer("preparado.txt")
        git(self.local, "add", "preparado.txt")
        self.assertTrue(self.commitar("a.txt")[0])
        self.assertEqual(["a.txt"], self.no_ultimo())
        self.assertIn("preparado.txt", self.estado(buscar=False).modificados)

    def test_apagado_e_renomeado(self):
        self.mexer("b.txt", "conteúdo comprido o bastante\n")
        self.assertTrue(self.commitar("b.txt")[0])
        git(self.local, "mv", "b.txt", "c.txt")
        ok, msg = self.commitar("c.txt")
        self.assertTrue(ok, msg)
        self.assertEqual(["b.txt", "c.txt"], self.no_ultimo())
        self.assertEqual([], self.estado(buscar=False).modificados)
        os.remove(os.path.join(self.local, "c.txt"))
        self.assertTrue(self.commitar("c.txt")[0])

    def test_nomes_com_caracteres_especiais_sao_literais(self):
        self.mexer("[1].txt")
        self.mexer("1.txt")
        ok, msg = self.commitar("[1].txt")
        self.assertTrue(ok, msg)
        self.assertEqual(["[1].txt"], self.no_ultimo())

    def test_mensagem_obrigatoria(self):
        self.mexer("a.txt")
        antes = self.total()
        ok, msg = self.commitar("a.txt", mensagem="  \n ")
        self.assertFalse(ok)
        self.assertIn("mensagem", msg)
        self.assertEqual(antes, self.total())

    def test_nada_escolhido(self):
        self.mexer("a.txt")
        self.assertFalse(nucleo.commitar(self.local, [], "x")[0])

    def test_arquivo_que_mudou_depois_da_revisao_e_recusado(self):
        self.mexer("a.txt", "visto\n")
        escolhidos = list(self.lista().values())
        self.mexer("a.txt", "outra coisa\n")
        ok, msg = nucleo.commitar(self.local, escolhidos, "x")
        self.assertFalse(ok)
        self.assertIn("mudou", msg)

    def test_executavel_e_bloqueado(self):
        self.mexer("App.exe")
        ok, msg = self.commitar("App.exe")
        self.assertFalse(ok)
        self.assertIn("executáveis", msg)
        self.assertTrue(self.commitar("App.exe", bloquear_executaveis=False)[0])

    def test_gancho_que_recusa_nao_deixa_arquivo_novo_preparado(self):
        gancho = os.path.join(self.local, ".git", "hooks", "pre-commit")
        escrever(gancho, "#!/bin/sh\necho recusado pelo gancho >&2\nexit 1\n")
        os.chmod(gancho, 0o755)
        self.mexer("n.txt")
        ok, msg = self.commitar("n.txt")
        self.assertFalse(ok)
        self.assertIn("recusado pelo gancho", msg)
        self.assertEqual(["n.txt"], self.estado(buscar=False).novos)

    def test_primeiro_commit_de_um_projeto(self):
        pasta = os.path.join(self.raiz, "zero")
        os.makedirs(pasta)
        git(pasta, "init", "-q", "-b", "main")
        git(pasta, "config", "user.name", "Ana")
        git(pasta, "config", "user.email", "ana@exemplo.invalid")
        escrever(os.path.join(pasta, "x.txt"), "x\n")
        ok, msg = nucleo.commitar(pasta, nucleo.alteracoes(pasta), "começo")
        self.assertTrue(ok, msg)


class TestRecusas(ComCommit):
    def motivo(self):
        return nucleo.motivo_para_nao_commitar(nucleo.inspecionar(self.local, buscar=False))

    def test_permitido(self):
        self.mexer("a.txt")
        self.assertEqual("", self.motivo())

    def test_nada_alterado(self):
        self.assertIn("não há alterações", self.motivo())

    def test_trava(self):
        self.mexer("a.txt")
        escrever(os.path.join(self.local, ".git", "index.lock"), "")
        self.assertIn("trava", self.motivo())

    def test_merge_em_andamento(self):
        self.mexer("a.txt")
        cabeca = nucleo.git(self.local, "rev-parse", "HEAD")[1]
        escrever(os.path.join(self.local, ".git", "MERGE_HEAD"), cabeca + "\n")
        self.assertIn("em andamento", self.motivo())

    def test_fora_de_um_ramo(self):
        git(self.local, "checkout", "-q", "--detach")
        self.mexer("a.txt")
        self.assertIn("ramo", self.motivo())

    def test_sem_autor_configurado(self):
        git(self.local, "config", "user.name", "")
        self.mexer("a.txt")
        ok, msg = self.commitar("a.txt")
        self.assertFalse(ok)
        self.assertIn("user.name", msg)

    def test_autor(self):
        self.assertEqual(("Ana Teste", "ana@exemplo.invalid"), nucleo.autor(self.local))


if __name__ == "__main__":
    unittest.main()
