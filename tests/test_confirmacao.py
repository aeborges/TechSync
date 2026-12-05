# -*- coding: utf-8 -*-
"""A tela que aparece antes de qualquer push."""
import unittest

from test_janela import ComJanela

from techsync import nucleo, servico
from techsync.gui import envio, estilo


def par(nome="App", **previa):
    estado = nucleo.Estado("C:/p/" + nome, ramo="main", acompanha="origin/main", a_frente=1)
    base = {"cabeca": "abc", "commits": [("abc", "muda")], "arquivos": ["a.txt"]}
    base.update(previa)
    return servico.Item(nome, "a_enviar", "", estado=estado), nucleo.Previa(**base)


class TestConfirmarEnvio(ComJanela):
    def abrir(self, *pares, bloquear=True):
        return envio.ConfirmarEnvio(self.raiz, list(pares), estilo.CLARO, bloquear)

    def desligado(self, tela):
        return tela.botao.instate(["disabled"])

    def test_fechar_sem_confirmar_nao_envia(self):
        tela = self.abrir(par())
        tela.destroy()
        self.assertEqual([], tela.confirmados)

    def test_mostra_commits_e_arquivos_e_confirma(self):
        item = par()
        tela = self.abrir(item)
        texto = tela.texto.get("1.0", "end")
        self.assertIn("muda", texto)
        self.assertIn("a.txt", texto)
        tela.confirmar()
        self.assertEqual([item], tela.confirmados)

    def test_executavel_fica_de_fora(self):
        bom, ruim = par("Bom"), par("Ruim", executaveis=["x.exe"])
        tela = self.abrir(bom, ruim)
        self.assertIn("NÃO SERÁ ENVIADO", tela.texto.get("1.0", "end"))
        tela.confirmar()
        self.assertEqual([bom], tela.confirmados)

    def test_so_executaveis_deixa_o_botao_desligado(self):
        tela = self.abrir(par(executaveis=["x.exe"]))
        self.assertTrue(self.desligado(tela))
        tela.confirmar()
        self.assertEqual([], tela.confirmados)

    def test_possivel_segredo_exige_marcar_que_conferiu(self):
        tela = self.abrir(par(suspeitos=[".env"]))
        self.assertTrue(self.desligado(tela))
        tela.confirmar()
        self.assertEqual([], tela.confirmados)
        tela.ciente.set(True)
        tela._liberar()
        self.assertFalse(self.desligado(tela))
        tela.confirmar()
        self.assertEqual(1, len(tela.confirmados))


if __name__ == "__main__":
    unittest.main()
