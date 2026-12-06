# -*- coding: utf-8 -*-
"""O menu de ajuda e as imagens que ele mostra."""
import os
import unittest

from test_janela import RAIZ, ComJanela

from techsync.gui import ajuda, estilo, janela

BOTOES = ("Verificar", "Atualizar", "Commit", "Enviar", "Clonar", "Salvar relatório", "Configurações")


def todo_o_texto():
    return "\n".join(t.titulo + "\n" + "\n".join(texto for _tipo, texto in t.blocos) for t in ajuda.TOPICOS)


def imagens():
    return [texto for t in ajuda.TOPICOS for tipo, texto in t.blocos if tipo == "imagem"]


class TestConteudo(unittest.TestCase):
    def test_explica_todos_os_botoes(self):
        for botao in BOTOES:
            self.assertIn(botao, todo_o_texto())

    def test_commit_um_por_vez_e_de_preferencia_na_ferramenta_de_desenvolvimento(self):
        texto = " ".join(t for _tipo, t in ajuda.topico("commit").blocos)
        for trecho in ("um por vez", "VS Code", "desenvolvendo"):
            self.assertIn(trecho, texto)

    def test_tem_imagens_das_telas_principais(self):
        for nome in ("principal.png", "commit.png", "envio.png", "configuracao.png"):
            self.assertIn(nome, imagens())

    def test_imagens_existem(self):
        for nome in imagens():
            self.assertTrue(os.path.isfile(os.path.join(ajuda.PASTA, nome)), nome)

    def test_manual_mostra_as_mesmas_telas(self):
        with open(os.path.join(RAIZ, "README.md"), encoding="utf-8") as f:
            manual = f.read()
        for nome in ("principal.png", "commit.png", "envio.png"):
            self.assertIn("assets/ajuda/" + nome, manual)

    def test_chaves_sem_repeticao(self):
        chaves = [t.chave for t in ajuda.TOPICOS]
        self.assertEqual(len(chaves), len(set(chaves)))


class TestJanelaDeAjuda(ComJanela):
    def test_abre_no_topico_pedido_com_a_imagem(self):
        tela = ajuda.JanelaDeAjuda(self.raiz, estilo.CLARO, "commit")
        self.assertIn("um por vez", tela.texto.get("1.0", "end"))
        self.assertTrue(tela.texto.image_names())

    def test_todos_os_topicos_abrem(self):
        tela = ajuda.JanelaDeAjuda(self.raiz, estilo.ESCURO)
        for t in ajuda.TOPICOS:
            tela.mostrar(t.chave)
            self.assertIn(t.titulo, tela.texto.get("1.0", "end"))

    def test_menu_traz_os_topicos_e_o_sobre(self):
        app = janela.Janela(self.raiz, self.cfg, self.arquivo)
        rotulos = [app.menu_ajuda.entrycget(i, "label") for i in range(app.menu_ajuda.index("end") + 1)
                   if app.menu_ajuda.type(i) == "command"]
        for t in ajuda.TOPICOS:
            self.assertIn(t.titulo, rotulos)
        self.assertIn("Sobre o TechSync", rotulos)

    def test_ajuda_reaproveita_a_mesma_janela(self):
        app = janela.Janela(self.raiz, self.cfg, self.arquivo)
        app.ajuda()
        primeira = app.tela_de_ajuda
        app.ajuda("enviar")
        self.assertIs(primeira, app.tela_de_ajuda)


if __name__ == "__main__":
    unittest.main()
