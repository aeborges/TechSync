# -*- coding: utf-8 -*-
"""Ajuda dentro do programa, com imagens das telas (geradas por tools/gerar_ajuda.py, com dados fictícios)."""
import os
import tkinter as tk
from collections import namedtuple
from tkinter import ttk

from . import estilo

PASTA = os.path.join(estilo.ASSETS, "ajuda")
Topico = namedtuple("Topico", "chave titulo blocos")


def p(texto):
    return "texto", texto


def item(texto):
    return "item", texto


def sub(texto):
    return "subtitulo", texto


def img(nome):
    return "imagem", nome


TOPICOS = (
    Topico("inicio", "Primeiros passos", (
        p("O TechSync mostra, em uma lista só, o que há no seu GitHub e nas pastas deste computador."),
        sub("Antes de abrir"),
        item("Instale o Git (obrigatório) e o GitHub CLI (recomendado, para ver os repositórios privados)."),
        item("No terminal, rode uma vez: gh auth login  e depois  gh auth setup-git"),
        sub("Na primeira abertura"),
        item("Informe a pasta dos projetos. O usuário do GitHub pode ficar em branco: vale a conta do GitHub CLI."),
        item("Testar acesso confirma se os repositórios aparecem."),
        img("configuracao.png"),
    )),
    Topico("tela", "A tela principal", (
        p("Os quadros no alto contam os projetos por situação. Clique em um quadro para filtrar e clique de novo "
          "para ver tudo. O campo Filtrar procura pelo nome."),
        img("principal.png"),
        sub("Situações"),
        item("Em dia: nada a fazer."),
        item("Atrasado: há novidades no GitHub para baixar."),
        item("A enviar: há commits feitos aqui que ainda não foram para o GitHub."),
        item("Não clonado: existe no GitHub, mas não neste computador."),
        item("Com alterações: há trabalho sem commit."),
        item("Precisa de atenção: erro, histórico divergente, trava do Git ou conflito do Dropbox."),
        p("Clique em um projeto para ver, embaixo, a pasta, o último commit e os arquivos alterados. Os botões "
          "Abrir pasta e Ver no GitHub ficam ao lado."),
    )),
    Topico("atualizar", "Verificar e atualizar", (
        sub("Verificar (F5)"),
        p("Consulta o GitHub e lê as pastas. Não altera nenhum arquivo seu. Faça isso ao sentar no computador."),
        sub("Atualizar"),
        p("Baixa as novidades somente por avanço rápido. Projeto com alterações sem commit ou histórico "
          "divergente fica como está, e o motivo aparece na tela."),
        p("Selecione projetos na lista para agir só neles. Sem seleção, o botão age em todos os atrasados."),
    )),
    Topico("commit", "Fazer commit", (
        p("Os commits são feitos um por vez: um projeto, um assunto, uma mensagem."),
        p("De preferência, faça o commit no VS Code (ou na ferramenta em que você está desenvolvendo), onde dá "
          "para testar e rever o código antes. No VS Code: Ctrl+Shift+G. Use o botão Commit… para ajustes "
          "simples."),
        img("commit.png"),
        sub("Passo a passo"),
        item("Selecione um único projeto e clique em Commit…"),
        item("Marque no quadrado os arquivos do assunto. Arquivos novos vêm desmarcados."),
        item("Clique no nome de cada arquivo para ver o que mudou: verde entrou, vermelho saiu."),
        item("Escreva a mensagem: o que mudou e por quê."),
        item("Confira o autor e clique em Commit. Nada é enviado ainda: use Enviar…"),
        sub("Proteções"),
        item("Só entra o que estiver marcado. O restante continua como estava."),
        item("Executáveis e instaladores são bloqueados; nomes com cara de senha ou chave pedem confirmação."),
        item("Se um arquivo mudar enquanto a tela está aberta, o commit é recusado para você conferir de novo."),
        item("Conflito, merge ou rebase em andamento e trava do Git impedem o commit."),
        item("Em projeto atrasado, o commit faz o histórico divergir. O ideal é atualizar antes."),
    )),
    Topico("enviar", "Enviar ao GitHub", (
        p("Enviar… faz o push de commits já feitos. Antes, mostra os commits e os arquivos; nada sai sem a sua "
          "confirmação."),
        img("envio.png"),
        item("O envio nunca é forçado."),
        item("Se o GitHub tiver commits que você não baixou, o envio é recusado."),
        item("Se o projeto mudar depois que você viu a lista, o envio é recusado."),
        item("A checagem de senhas olha só o nome dos arquivos: revise o conteúdo antes de confirmar."),
    )),
    Topico("clonar", "Clonar e relatório", (
        sub("Clonar"),
        p("Baixa os repositórios marcados como Não clonado para a pasta dos projetos (ou para a subpasta "
          "definida nas configurações). Clonar não executa nada do que foi baixado."),
        sub("Salvar relatório…"),
        p("Grava um resumo em Markdown com a situação de cada projeto. O relatório cita nomes de projetos: "
          "cuidado ao compartilhar."),
        sub("Entre dois computadores"),
        item("Ao terminar em um: commit e Enviar…"),
        item("Ao começar no outro: Verificar e Atualizar."),
    )),
    Topico("configurar", "Configurações", (
        p("O botão Configurações muda a conta, as pastas, o que ignorar e o tema. Cada computador tem o seu "
          "arquivo .json, fora da pasta do programa."),
        img("configuracao_avancado.png"),
        item("Pasta espelho (Dropbox) é opcional e usada só no relatório."),
        item("Ligue a confiança em pastas de outro usuário somente para pastas que são suas."),
    )),
    Topico("problemas", "Se algo der errado", (
        sub("O Git não está instalado"),
        p("Instale o Git e abra o TechSync de novo."),
        sub("O GitHub não respondeu"),
        p("Confira a rede e o acesso. No terminal, git -C <pasta> fetch mostra o motivo."),
        sub("Dubious ownership"),
        p("Se a pasta é sua, ligue a opção de confiar em pastas de outro usuário, em Configurações."),
        sub("O histórico divergiu"),
        p("Há commits dos dois lados. O TechSync não faz merge: resolva no VS Code ou na sua ferramenta."),
        sub("Limite de consultas sem login"),
        p("Entre com gh auth login ou espere uma hora."),
    )),
)


def topico(chave):
    return next((t for t in TOPICOS if t.chave == chave), TOPICOS[0])


class JanelaDeAjuda(tk.Toplevel):
    def __init__(self, mestre, cores, chave=""):
        super().__init__(mestre)
        self.title("TechSync — ajuda")
        self.configure(bg=cores["fundo"])
        largura = min(1260, self.winfo_screenwidth() - 40)
        altura = min(780, self.winfo_screenheight() - 90)
        self.geometry(f"{largura}x{altura}")
        self.minsize(820, 480)
        self._imagens = {}
        corpo = ttk.Frame(self, padding=14)
        corpo.pack(fill="both", expand=True)

        indice = estilo.cartao(corpo, cores)
        indice.pack(side="left", fill="y", padx=(0, 10))
        self.indice = tk.Listbox(indice, width=26, bg=cores["cartao"], fg=cores["texto"], relief="flat",
                                 highlightthickness=0, activestyle="none", font=(estilo.FONTE, 10),
                                 selectbackground=cores["destaque"], selectforeground=cores["sobre_destaque"],
                                 exportselection=False)
        self.indice.pack(fill="both", expand=True, padx=6, pady=6)
        for t in TOPICOS:
            self.indice.insert("end", " " + t.titulo)
        self.indice.bind("<<ListboxSelect>>", lambda _e: [self.mostrar(TOPICOS[i].chave)
                                                          for i in self.indice.curselection()])

        quadro = estilo.cartao(corpo, cores)
        quadro.pack(side="left", fill="both", expand=True)
        self.texto = tk.Text(quadro, bg=cores["cartao"], fg=cores["texto"], relief="flat", wrap="word",
                             font=(estilo.FONTE, 10), padx=12, pady=12, cursor="arrow", spacing1=2, spacing3=4)
        barra = ttk.Scrollbar(quadro, command=self.texto.yview)
        self.texto.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.texto.pack(fill="both", expand=True)
        self.texto.tag_configure("titulo", font=(estilo.FONTE, 16, "bold"), foreground=cores["marca_b"],
                                 spacing3=10)
        self.texto.tag_configure("subtitulo", font=(estilo.FONTE, 11, "bold"), spacing1=10)
        self.texto.tag_configure("item", lmargin1=14, lmargin2=28)
        self.bind("<Escape>", lambda _e: self.destroy())
        self.mostrar(chave or TOPICOS[0].chave)

    def _imagem(self, nome):
        if nome not in self._imagens:
            try:
                self._imagens[nome] = tk.PhotoImage(master=self, file=os.path.join(PASTA, nome))
            except tk.TclError:
                self._imagens[nome] = None
        return self._imagens[nome]

    def mostrar(self, chave):
        t = topico(chave)
        n = TOPICOS.index(t)
        self.indice.selection_clear(0, "end")
        self.indice.selection_set(n)
        self.texto.configure(state="normal")
        self.texto.delete("1.0", "end")
        self.texto.insert("end", t.titulo + "\n", "titulo")
        for tipo, valor in t.blocos:
            if tipo == "imagem":
                imagem = self._imagem(valor)
                if imagem:
                    self.texto.image_create("end", image=imagem, pady=8)
                    self.texto.insert("end", "\n")
            elif tipo == "item":
                self.texto.insert("end", "•  " + valor + "\n", "item")
            else:
                self.texto.insert("end", valor + "\n", tipo)
        self.texto.configure(state="disabled")
        self.texto.yview_moveto(0)
