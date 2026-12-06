# -*- coding: utf-8 -*-
"""A janela abre, mostra o resultado e a tela de configuração grava o .json."""
import gc
import os
import shutil
import sys
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, RAIZ)

from techsync import config, github, nucleo, servico  # noqa: E402
from techsync.gui import configuracao, estilo, janela  # noqa: E402

estilo.limpar_tcl_herdado()


def resultado():
    atrasado = nucleo.Estado("C:/p/App", remoto="git@github.com:ana/App.git", ramo="main", atras=2)
    return servico.Resultado(
        [servico.Item("App", "atrasado", "2 commit(s) para baixar", estado=atrasado),
         servico.Item("Novo", "nao_clonado", "privado", repo=github.Repo("ana", "Novo"))],
        github.Consulta("ana", "login"))


class ComJanela(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp(prefix="tjan_")
        self.addCleanup(shutil.rmtree, self.pasta, True)
        self.arquivo = os.path.join(self.pasta, "config.json")
        self.cfg = config.padrao()
        self.cfg["pasta_projetos"] = self.pasta
        try:
            self.raiz = tk.Tk()
        except tk.TclError as erro:
            self.skipTest(f"sem tela: {erro}")
        self.raiz.withdraw()
        self.addCleanup(self._soltar)
        self.addCleanup(self.raiz.destroy)

    def _soltar(self):
        """Recolhe aqui, na thread principal: se uma thread de outro teste recolher objetos do Tk, o Tcl aborta."""
        self.app = self.raiz = None
        gc.collect()

    def esperar(self, condicao, limite=30):
        fim = time.time() + limite
        while not condicao():
            self.assertLess(time.time(), fim, "a operação não terminou")
            self.raiz.update()
            time.sleep(0.02)


class TestJanela(ComJanela):
    def setUp(self):
        super().setUp()
        self.app = janela.Janela(self.raiz, self.cfg, self.arquivo)

    def linhas(self):
        return [self.app.lista.item(i, "values")[0] for i in self.app.lista.get_children()]

    def test_mostra_itens_e_contadores(self):
        self.app.mostrar(resultado())
        self.assertEqual(["App", "Novo"], self.linhas())
        self.assertEqual("1", self.app.contadores["atrasado"].cget("text"))

    def test_filtra_por_texto_e_por_situacao(self):
        self.app.mostrar(resultado())
        self.app.busca.set("nov")
        self.assertEqual(["Novo"], self.linhas())
        self.app.busca.set("")
        self.app.filtrar_por("atrasado")
        self.assertEqual(["App"], self.linhas())
        self.app.filtrar_por("atrasado")  # clicar de novo desfaz
        self.assertEqual(2, len(self.linhas()))

    def test_alvos_sao_a_selecao_ou_todos_os_que_se_aplicam(self):
        self.app.mostrar(resultado())
        self.assertEqual(["Novo"], [i.nome for i in self.app.alvos("nao_clonado")])
        self.app.lista.selection_set(self.app.lista.get_children()[0])
        self.assertEqual([], self.app.alvos("nao_clonado"))

    def test_botoes_acompanham_o_que_ha_para_fazer(self):
        self.assertTrue(self.app.botoes["atualizar"].instate(["disabled"]))
        self.app.mostrar(resultado())
        self.assertFalse(self.app.botoes["atualizar"].instate(["disabled"]))
        self.assertFalse(self.app.botoes["clonar"].instate(["disabled"]))
        self.assertTrue(self.app.botoes["enviar"].instate(["disabled"]))

    def test_verificacao_roda_em_segundo_plano(self):
        with mock.patch.object(servico, "verificar", return_value=resultado()):
            self.app.verificar()
            self.assertTrue(self.app.ocupada)
            self.esperar(lambda: not self.app.ocupada)
        self.assertEqual(2, len(self.linhas()))

    def test_erro_na_operacao_aparece_e_libera_a_janela(self):
        with mock.patch.object(servico, "verificar", side_effect=RuntimeError("quebrou")), \
                mock.patch.object(janela.messagebox, "showerror") as aviso:
            self.app.verificar()
            self.esperar(lambda: not self.app.ocupada)
        self.assertIn("quebrou", aviso.call_args.args[1])

    def test_nao_inicia_duas_operacoes_juntas(self):
        self.app.ocupada = True
        with mock.patch.object(servico, "verificar") as v:
            self.app.verificar()
        v.assert_not_called()


class TestTelaDeConfiguracao(ComJanela):
    def abrir(self, primeira=True):
        return configuracao.TelaConfiguracao(self.raiz, config.padrao(), self.arquivo, estilo.CLARO,
                                             primeira=primeira)

    def test_campos_viram_configuracao(self):
        tela = self.abrir()
        tela.campos["usuario"].set(" ana ")
        tela.campos["pasta_projetos"].set(self.pasta)
        tela.campos["ignorar_repositorios"].set("a, b ,, c")
        tela.campos["incluir_arquivados"].set(True)
        tela.salvar()
        cfg = config.carregar(self.arquivo)
        self.assertEqual(("ana", ["a", "b", "c"], True),
                         (cfg["github"]["usuario"], cfg["ignorar_repositorios"], cfg["github"]["incluir_arquivados"]))
        self.assertEqual(cfg, tela.resultado)

    def test_nao_salva_sem_a_pasta_dos_projetos(self):
        tela = self.abrir()
        with mock.patch.object(configuracao.messagebox, "showerror") as aviso:
            tela.salvar()
        aviso.assert_called_once()
        self.assertFalse(os.path.exists(self.arquivo))

    def test_nao_salva_usuario_invalido(self):
        tela = self.abrir()
        tela.campos["pasta_projetos"].set(self.pasta)
        tela.campos["usuario"].set("a b")
        with mock.patch.object(configuracao.messagebox, "showerror"):
            tela.salvar()
        self.assertIsNone(tela.resultado)

    def test_ida_e_volta_nao_muda_nada(self):
        cfg = config.padrao()
        cfg["pasta_projetos"] = self.pasta
        cfg["pastas_agrupadoras"] = ["Grupo"]
        tela = configuracao.TelaConfiguracao(self.raiz, cfg, self.arquivo, estilo.ESCURO)
        self.assertEqual(config.normalizar(cfg), tela.montar())


if __name__ == "__main__":
    unittest.main()
