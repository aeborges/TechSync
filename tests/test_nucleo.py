# -*- coding: utf-8 -*-
"""Testes com repositórios Git reais em pasta temporária (sem rede)."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from techsync import nucleo, relatorio  # noqa: E402


def git(pasta, *args):
    subprocess.run(["git", "-C", pasta, "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   check=True, capture_output=True)


def escrever(caminho, texto):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)


class ComRepos(unittest.TestCase):
    """origem.git (nu) <- autor (publica) -> local (fica para trás)."""

    def setUp(self):
        self.raiz = tempfile.mkdtemp(prefix="tsync_")
        self.addCleanup(shutil.rmtree, self.raiz, True)
        self.origem = os.path.join(self.raiz, "origem.git")
        self.autor = os.path.join(self.raiz, "autor")
        self.local = os.path.join(self.raiz, "pc", "App")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.origem], check=True)
        subprocess.run(["git", "clone", "-q", self.origem, self.autor], check=True, capture_output=True)
        git(self.autor, "checkout", "-q", "-b", "main")
        self.publicar("a.txt", "1\n")
        subprocess.run(["git", "clone", "-q", self.origem, self.local], check=True, capture_output=True)

    def publicar(self, nome, texto):
        escrever(os.path.join(self.autor, nome), texto)
        git(self.autor, "add", nome)
        git(self.autor, "commit", "-q", "-m", nome)
        git(self.autor, "push", "-q", "-u", "origin", "main")

    def estado(self, buscar=True):
        return nucleo.inspecionar(self.local, buscar=buscar)


class TestInspecionar(ComRepos):
    def test_em_dia(self):
        e = self.estado()
        self.assertEqual((0, 0, [], []), (e.atras, e.a_frente, e.modificados, e.novos))

    def test_atrasado(self):
        self.publicar("b.txt", "2\n")
        self.assertEqual(1, self.estado().atras)

    def test_commit_nao_enviado(self):
        escrever(os.path.join(self.local, "c.txt"), "3\n")
        git(self.local, "add", "c.txt")
        git(self.local, "commit", "-q", "-m", "c")
        self.assertEqual(1, self.estado().a_frente)
        self.assertEqual(1, self.estado().fora_do_remoto)

    def test_modificado_e_novo_com_acento(self):
        escrever(os.path.join(self.local, "a.txt"), "mudou\n")
        escrever(os.path.join(self.local, "pasta", "memória 1.txt"), "x\n")
        e = self.estado()
        self.assertEqual(["a.txt"], e.modificados)
        self.assertEqual(["pasta/memória 1.txt"], e.novos)

    def test_sem_remoto(self):
        git(self.local, "remote", "remove", "origin")
        self.assertEqual("", self.estado().remoto)

    def test_inspecionar_nao_reescreve_o_indice(self):
        # no Dropbox, reescrever .git/index gera sincronização à toa
        indice = os.path.join(self.local, ".git", "index")
        os.utime(os.path.join(self.local, "a.txt"), (1, 1))
        with open(indice, "rb") as f:
            antes = f.read()
        self.estado()
        with open(indice, "rb") as f:
            self.assertEqual(antes, f.read())


class TestAtualizar(ComRepos):
    def cabeca(self):
        return nucleo.git(self.local, "rev-parse", "HEAD")[1]

    def test_avanca_repo_limpo(self):
        self.publicar("b.txt", "2\n")
        e = self.estado()
        self.assertEqual("", nucleo.motivo_para_nao_atualizar(e))
        ok, _ = nucleo.atualizar(e)
        self.assertTrue(ok)
        self.assertTrue(os.path.isfile(os.path.join(self.local, "b.txt")))

    def test_nao_toca_em_repo_com_modificacao(self):
        self.publicar("b.txt", "2\n")
        escrever(os.path.join(self.local, "a.txt"), "meu trabalho\n")
        antes = self.cabeca()
        e = self.estado()
        self.assertIn("sem commit", nucleo.motivo_para_nao_atualizar(e))
        self.assertFalse(nucleo.atualizar(e)[0])
        self.assertEqual(antes, self.cabeca())

    def test_nao_faz_merge_quando_divergiu(self):
        self.publicar("b.txt", "2\n")
        escrever(os.path.join(self.local, "c.txt"), "3\n")
        git(self.local, "add", "c.txt")
        git(self.local, "commit", "-q", "-m", "c")
        e = self.estado()
        self.assertIn("divergiu", nucleo.motivo_para_nao_atualizar(e))
        self.assertFalse(nucleo.atualizar(e)[0])

    def test_nao_toca_com_trava_do_git(self):
        self.publicar("b.txt", "2\n")
        e = self.estado()
        escrever(os.path.join(self.local, ".git", "index.lock"), "")
        e = self.estado(buscar=False)
        self.assertIn("trava", nucleo.motivo_para_nao_atualizar(e))

    def test_nao_toca_com_copia_em_conflito_no_git(self):
        self.publicar("b.txt", "2\n")
        self.estado()
        escrever(os.path.join(self.local, ".git", "index (PC's conflicted copy 2026-12-05)"), "")
        self.assertIn("conflito", nucleo.motivo_para_nao_atualizar(self.estado()))

    def test_arquivo_novo_nao_impede_avanco(self):
        self.publicar("b.txt", "2\n")
        escrever(os.path.join(self.local, "solto.txt"), "x\n")
        self.assertTrue(nucleo.atualizar(self.estado())[0])

    def test_arquivo_novo_que_seria_sobrescrito_fica_intacto(self):
        self.publicar("b.txt", "2\n")
        escrever(os.path.join(self.local, "b.txt"), "meu\n")
        self.assertFalse(nucleo.atualizar(self.estado())[0])
        with open(os.path.join(self.local, "b.txt"), encoding="utf-8") as f:
            self.assertEqual("meu\n", f.read())


class TestVarredura(ComRepos):
    def test_acha_repos_e_pula_pastas_ignoradas(self):
        os.makedirs(os.path.join(self.raiz, "pc", "X", ".venv", "y", ".git"))
        achados = nucleo.achar_repos(os.path.join(self.raiz, "pc"), {".venv"})
        self.assertEqual([self.local], achados)

    def test_pastas_sem_git(self):
        os.makedirs(os.path.join(self.raiz, "pc", "Time", "SemGit"))
        os.makedirs(os.path.join(self.raiz, "pc", "Solto"))
        achados = nucleo.pastas_sem_git(os.path.join(self.raiz, "pc"), ["Time"], set())
        self.assertEqual(["Solto", "Time/SemGit"], achados)

    def test_nome_do_repo_a_partir_da_url(self):
        for url in ("git@github.com:fulano/App.git", "https://github.com/fulano/App",
                    "git@github.com:fulano/App"):
            self.assertEqual("app", nucleo.nome_do_remoto(url))

    def test_nao_versionado_que_falta_no_dropbox(self):
        dbx = os.path.join(self.raiz, "dbx")
        pend = os.path.join(self.raiz, "pend")
        escrever(os.path.join(self.local, "falta.txt"), "1\n")
        escrever(os.path.join(self.local, "igual.txt"), "2\n")
        escrever(os.path.join(self.local, "levado.txt"), "3\n")
        escrever(os.path.join(dbx, "App", "igual.txt"), "2\n")
        escrever(os.path.join(pend, "App", "levado.txt"), "3\n")
        faltam = relatorio.nao_versionados_fora_do_dropbox(
            self.estado(), os.path.join(self.raiz, "pc"), [dbx, pend])
        self.assertEqual(["falta.txt"], faltam)


class TestOndeEstaOMaisNovo(ComRepos):
    def setUp(self):
        super().setUp()
        self.dbx = os.path.join(self.raiz, "dbx", "App")
        subprocess.run(["git", "clone", "-q", self.origem, self.dbx], check=True, capture_output=True)

    def comparar(self):
        return nucleo.comparar(self.local, self.dbx)

    def commitar(self, pasta, nome):
        escrever(os.path.join(pasta, nome), nome)
        git(pasta, "add", nome)
        git(pasta, "commit", "-q", "-m", nome)

    def test_iguais(self):
        self.assertEqual(("", []), self.comparar())

    def test_dropbox_mais_novo(self):
        self.commitar(self.dbx, "d.txt")
        self.assertEqual("Dropbox mais novo", self.comparar()[0])

    def test_local_mais_novo(self):
        self.commitar(self.local, "l.txt")
        self.assertEqual("local mais novo", self.comparar()[0])

    def test_divergiram(self):
        self.commitar(self.local, "l.txt")
        self.commitar(self.dbx, "d.txt")
        self.assertEqual("divergiram", self.comparar()[0])

    def test_edicao_que_so_existe_no_dropbox(self):
        escrever(os.path.join(self.dbx, "a.txt"), "editado no notebook\n")
        escrever(os.path.join(self.dbx, "novo.txt"), "x\n")
        self.assertEqual(["a.txt", "novo.txt"], self.comparar()[1])

    def test_edicao_ja_levada_para_o_local_nao_aparece(self):
        escrever(os.path.join(self.dbx, "a.txt"), "editado\n")
        with open(os.path.join(self.local, "a.txt"), "wb") as f:
            f.write(b"editado\r\n")  # só muda o fim de linha
        self.assertEqual([], self.comparar()[1])

    def test_conteudo_antigo_do_dropbox_nao_aparece(self):
        self.publicar("a.txt", "2\n")
        git(self.local, "pull", "-q")
        escrever(os.path.join(self.dbx, "a.txt"), "2\n")  # parado no commit velho, com o conteúdo já publicado
        self.assertEqual([], self.comparar()[1])


if __name__ == "__main__":
    unittest.main()
