# -*- coding: utf-8 -*-
"""A tela de commit e o botão que a abre."""
import os
import unittest
from unittest import mock

from test_commit import ComCommit
from test_janela import ComJanela

from techsync import nucleo, servico
from techsync.gui import commit, estilo, janela

AUTOR = ("Ana", "ana@exemplo.invalid")


def item(nome="App", **estado):
    e = nucleo.Estado("C:/p/" + nome, ramo="main", modificados=["a.txt"], **estado)
    return servico.Item(nome, "alteracoes", "", estado=e)


def alteracoes():
    return [nucleo.Alteracao("a.txt", "modificado"), nucleo.Alteracao("novo.txt", "novo"),
            nucleo.Alteracao(".env", "novo"), nucleo.Alteracao("App.exe", "novo")]


class TestTelaDeCommit(ComJanela):
    def abrir(self, quem=None, **kw):
        base = {"bloquear_executaveis": True, "diferenca": lambda a: "conteúdo de " + a.caminho}
        base.update(kw)
        return commit.TelaDeCommit(self.raiz, quem or item(), alteracoes(), AUTOR, estilo.CLARO, **base)

    def escrever(self, tela, texto="ajuste"):
        tela.mensagem.insert("1.0", texto)
        tela.liberar()

    def nomes(self, tela):
        return [a.caminho for a in tela.escolhidos()]

    def desligado(self, tela):
        return tela.botao.instate(["disabled"])

    def test_avisa_um_por_vez_e_sugere_a_ferramenta_de_desenvolvimento(self):
        for trecho in ("um por vez", "VS Code", "desenvolvendo"):
            self.assertIn(trecho, commit.AVISO)
        self.assertEqual(commit.AVISO, self.abrir().aviso.cget("text"))

    def test_arquivos_novos_vem_desmarcados(self):
        self.assertEqual(["a.txt"], self.nomes(self.abrir()))

    def test_marcar_e_desmarcar(self):
        tela = self.abrir()
        tela.alternar("novo.txt")
        tela.alternar("a.txt")
        self.assertEqual(["novo.txt"], self.nomes(tela))

    def test_executavel_nao_marca(self):
        tela = self.abrir()
        tela.alternar("App.exe")
        self.assertNotIn("App.exe", self.nomes(tela))

    def test_mostra_o_que_mudou(self):
        tela = self.abrir()
        tela.ver("novo.txt")
        self.assertIn("conteúdo de novo.txt", tela.diferenca.get("1.0", "end"))

    def test_exige_mensagem(self):
        tela = self.abrir()
        self.assertTrue(self.desligado(tela))
        self.escrever(tela)
        self.assertFalse(self.desligado(tela))

    def test_exige_algum_arquivo(self):
        tela = self.abrir()
        self.escrever(tela)
        tela.alternar("a.txt")
        self.assertTrue(self.desligado(tela))

    def test_segredo_marcado_exige_conferencia(self):
        tela = self.abrir()
        self.escrever(tela)
        tela.alternar(".env")
        self.assertTrue(self.desligado(tela))
        tela.ciente.set(True)
        tela.liberar()
        self.assertFalse(self.desligado(tela))

    def test_projeto_atrasado_avisa_que_vai_divergir(self):
        tela = self.abrir(item(atras=2))
        self.escrever(tela)
        self.assertIn("divergir", tela.caixa_ciente.cget("text"))
        self.assertTrue(self.desligado(tela))

    def test_mostra_o_autor(self):
        self.assertIn("ana@exemplo.invalid", self.abrir().autor.cget("text"))

    def test_confirmar_devolve_escolha_e_mensagem(self):
        tela = self.abrir()
        self.escrever(tela, "corrige a")
        tela.confirmar()
        self.assertEqual((["a.txt"], "corrige a"), ([a.caminho for a in tela.confirmado[0]], tela.confirmado[1]))

    def test_cancelar_guarda_o_rascunho_da_mensagem(self):
        tela = self.abrir()
        self.escrever(tela, "meio escrita")
        tela.fechar()
        self.assertIsNone(tela.confirmado)
        self.assertEqual("meio escrita", tela.rascunho)
        self.assertIn("meio escrita", self.abrir(rascunho="meio escrita").mensagem.get("1.0", "end"))


class TestBotaoCommit(ComJanela):
    def setUp(self):
        super().setUp()
        self.app = janela.Janela(self.raiz, self.cfg, self.arquivo)

    def test_ligado_so_quando_ha_alteracoes(self):
        self.assertTrue(self.app.botoes["commit"].instate(["disabled"]))
        self.app.mostrar(servico.Resultado([item()]))
        self.assertFalse(self.app.botoes["commit"].instate(["disabled"]))

    def test_com_varios_projetos_explica_que_e_um_por_vez(self):
        self.app.mostrar(servico.Resultado([item("A"), item("B")]))
        with mock.patch.object(janela.messagebox, "showinfo") as aviso, \
                mock.patch.object(servico, "preparar_commit") as preparar:
            self.app.commitar()
        preparar.assert_not_called()
        for trecho in ("um por vez", "VS Code"):
            self.assertIn(trecho, aviso.call_args.args[1])

    def test_recusa_aparece_sem_abrir_a_tela(self):
        self.app.mostrar(servico.Resultado([item()]))
        with mock.patch.object(servico, "preparar_commit", return_value=servico.Rascunho(motivo="há trava")), \
                mock.patch.object(janela.messagebox, "showwarning") as aviso:
            self.app.commitar()
            self.esperar(lambda: aviso.called)
        self.assertIn("há trava", aviso.call_args.args[1])


class TestFluxoNaJanela(ComJanela, ComCommit):
    """Do botão ao commit, com um repositório de verdade."""

    def setUp(self):
        ComCommit.setUp(self)
        ComJanela.setUp(self)
        self.app = janela.Janela(self.raiz, self.cfg, self.arquivo)

    def test_commit_pela_janela(self):
        self.mexer("a.txt")
        alvo = servico.Item("App", "alteracoes", "", estado=self.estado(buscar=False))
        self.app.mostrar(servico.Resultado([alvo]))
        antes = self.total()

        def preencher(tela):
            tela.mensagem.insert("1.0", "pela janela")
            tela.confirmar()

        with mock.patch.object(self.app, "_modal", side_effect=preencher),                 mock.patch.object(servico, "verificar", return_value=servico.Resultado()):
            self.app.commitar()
            self.esperar(lambda: self.total() > antes and not self.app.ocupada
                         and "Commit" in self.app.mensagem.cget("text"))
        self.assertEqual(["a.txt"], self.no_ultimo())


class TestServico(ComCommit):
    def test_prepara_e_commita(self):
        self.mexer("a.txt")
        alvo = servico.Item("App", "alteracoes", "", estado=self.estado(buscar=False))
        r = servico.preparar_commit(alvo)
        self.assertEqual(("", ["a.txt"], "Ana Teste"), (r.motivo, [a.caminho for a in r.alteracoes], r.autor[0]))
        cfg = {"bloquear_envio_de_executaveis": True}
        feito = servico.commitar(cfg, alvo, r.alteracoes, "ajuste")
        self.assertTrue(feito.ok, feito.mensagem)


if __name__ == "__main__":
    unittest.main()
