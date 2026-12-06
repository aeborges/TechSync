# -*- coding: utf-8 -*-
"""Janela principal."""
import datetime as dt
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

from .. import __autor__, __version__, github, nucleo, servico
from . import ajuda, commit, configuracao, envio, estilo

COR_DA_SITUACAO = {"problema": "erro", "atrasado": "alerta", "a_enviar": "info", "nao_clonado": "info",
                   "alteracoes": "alerta", "sem_github": "mudo", "em_dia": "sucesso"}
CARTOES = ("em_dia", "atrasado", "a_enviar", "nao_clonado", "alteracoes", "problema")
ACOES = {"atualizar": "atrasado", "enviar": "a_enviar", "clonar": "nao_clonado"}


def abrir_pasta(caminho):
    if sys.platform == "win32":
        os.startfile(caminho)  # só pastas chegam aqui
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", caminho])


class Janela:
    def __init__(self, raiz, cfg, arquivo):
        self.raiz, self.cfg, self.arquivo = raiz, cfg, arquivo
        self.resultado = servico.Resultado()
        self.ocupada = False
        self.filtro = ""
        self.busca = tk.StringVar(raiz)
        self.fila = queue.Queue()
        self._por_linha = {}
        self.rascunhos = {}  # mensagens de commit ainda não usadas, por pasta
        self.tela_de_ajuda = None
        raiz.title("TechSync")
        raiz.geometry("1040x660")
        raiz.minsize(940, 540)
        self.quadro = None
        self._desenhar()
        self.busca.trace_add("write", lambda *_: self._preencher())
        raiz.bind("<F5>", lambda _e: self.verificar())
        raiz.bind("<F1>", lambda _e: self.ajuda())

    # ---- desenho -----------------------------------------------------------
    def _desenhar(self):
        if self.quadro:
            self.quadro.destroy()
        self.cores = c = estilo.paleta(self.cfg["tema"])
        estilo.aplicar_tema(self.raiz, c)
        estilo.barra_de_titulo(self.raiz, c)
        self.quadro = ttk.Frame(self.raiz)
        self.quadro.pack(fill="both", expand=True)
        self._cabecalho()
        corpo = ttk.Frame(self.quadro, padding=(16, 12, 16, 10))
        corpo.pack(fill="both", expand=True)
        self._cartoes(corpo)
        self._ferramentas(corpo)
        self._rodape(corpo)
        self._detalhes(corpo)
        self._lista(corpo)
        self._preencher()

    def _cabecalho(self):
        c = self.cores
        faixa = tk.Frame(self.quadro, bg=c["cartao"])
        faixa.pack(fill="x")
        dentro = tk.Frame(faixa, bg=c["cartao"])
        dentro.pack(fill="x", padx=16, pady=10)
        try:
            self._logo = tk.PhotoImage(master=self.raiz, file=estilo.LOGO)
            tk.Label(dentro, image=self._logo, bg=c["cartao"]).pack(side="left", padx=(0, 10))
        except tk.TclError:
            pass
        nomes = tk.Frame(dentro, bg=c["cartao"])
        nomes.pack(side="left")
        marca = tk.Frame(nomes, bg=c["cartao"])
        marca.pack(anchor="w")
        for texto, cor in (("TECH", "marca_a"), ("SYNC", "marca_b")):
            tk.Label(marca, text=texto, bg=c["cartao"], fg=c[cor], font=(estilo.FONTE, 17, "bold"),
                     padx=0, bd=0).pack(side="left")
        self.subtitulo = ttk.Label(nomes, text="", style="CardMudo.TLabel")
        self.subtitulo.pack(anchor="w")
        botao = ttk.Button(dentro, text="Ajuda  ▾")
        botao.configure(command=lambda: self._abrir_menu(botao))
        botao.pack(side="right")
        self.menu_ajuda = tk.Menu(botao, tearoff=False, bg=c["cartao"], fg=c["texto"],
                                  activebackground=c["destaque"], activeforeground=c["sobre_destaque"])
        for t in ajuda.TOPICOS:
            self.menu_ajuda.add_command(label=t.titulo, command=lambda chave=t.chave: self.ajuda(chave))
        self.menu_ajuda.add_separator()
        self.menu_ajuda.add_command(label="Sobre o TechSync", command=self.sobre)
        self.botao_config = ttk.Button(dentro, text="Configurações", command=self.configurar)
        self.botao_config.pack(side="right", padx=8)
        tk.Frame(self.quadro, bg=c["borda"], height=1).pack(fill="x")

    def _cartoes(self, corpo):
        c = self.cores
        linha = ttk.Frame(corpo)
        linha.pack(fill="x")
        self.contadores, self.quadros_de_contagem = {}, {}
        for n, situacao in enumerate(CARTOES):
            q = estilo.cartao(linha, c, cursor="hand2")
            q.grid(row=0, column=n, sticky="nsew", padx=(0 if n == 0 else 8, 0))
            linha.columnconfigure(n, weight=1, uniform="cartoes")
            numero = tk.Label(q, text="–", bg=c["cartao"], fg=c[COR_DA_SITUACAO[situacao]],
                              font=(estilo.FONTE, 20, "bold"))
            numero.pack(anchor="w", padx=12, pady=(6, 0))
            nome = tk.Label(q, text=servico.SITUACOES[situacao], bg=c["cartao"], fg=c["mudo"],
                            font=(estilo.FONTE, 9))
            nome.pack(anchor="w", padx=12, pady=(0, 8))
            for parte in (q, numero, nome):
                parte.bind("<Button-1>", lambda _e, s=situacao: self.filtrar_por(s))
            self.contadores[situacao], self.quadros_de_contagem[situacao] = numero, q

    def _ferramentas(self, corpo):
        barra = ttk.Frame(corpo)
        barra.pack(fill="x", pady=10)
        self.botoes = {}
        for nome, texto, comando, estiloso in (("verificar", "Verificar  (F5)", self.verificar, "Accent.TButton"),
                                               ("atualizar", "Atualizar", self.atualizar, "TButton"),
                                               ("commit", "Commit…", self.commitar, "TButton"),
                                               ("enviar", "Enviar…", self.enviar, "TButton"),
                                               ("clonar", "Clonar", self.clonar, "TButton"),
                                               ("relatorio", "Salvar relatório…", self.salvar_relatorio, "TButton")):
            botao = ttk.Button(barra, text=texto, command=comando, style=estiloso)
            botao.pack(side="left", padx=(0, 8))
            self.botoes[nome] = botao
        ttk.Entry(barra, textvariable=self.busca, width=18).pack(side="right")
        ttk.Label(barra, text="Filtrar", style="Mudo.TLabel").pack(side="right", padx=6)

    def _lista(self, corpo):
        q = estilo.cartao(corpo, self.cores)
        q.pack(fill="both", expand=True)
        self.lista = ttk.Treeview(q, columns=("nome", "situacao", "ramo", "detalhe"), show="headings",
                                  selectmode="extended")
        for coluna, titulo, largura, estica in (("nome", "PROJETO", 260, False), ("situacao", "SITUAÇÃO", 140, False),
                                                ("ramo", "RAMO", 180, False), ("detalhe", "DETALHE", 360, True)):
            self.lista.heading(coluna, text=titulo, anchor="w")
            self.lista.column(coluna, width=largura, stretch=estica, anchor="w")
        for situacao, cor in COR_DA_SITUACAO.items():
            self.lista.tag_configure(situacao, foreground=self.cores[cor if cor != "sucesso" else "texto"])
        barra = ttk.Scrollbar(q, command=self.lista.yview)
        self.lista.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<<TreeviewSelect>>", lambda _e: self._selecionou())
        self.lista.bind("<Double-1>", lambda _e: self.abrir_selecionado())
        self.vazio = ttk.Label(self.lista, text="", style="CardMudo.TLabel")

    def _detalhes(self, corpo):
        q = estilo.cartao(corpo, self.cores)
        q.pack(side="bottom", fill="x", pady=(10, 0))
        botoes = tk.Frame(q, bg=self.cores["cartao"])
        botoes.pack(side="right", padx=10, pady=8, anchor="n")
        self.botao_pasta = ttk.Button(botoes, text="Abrir pasta", command=self.abrir_selecionado)
        self.botao_pasta.pack(fill="x")
        self.botao_web = ttk.Button(botoes, text="Ver no GitHub", command=self.abrir_no_github)
        self.botao_web.pack(fill="x", pady=(6, 0))
        self.detalhe = tk.Text(q, height=5, bg=self.cores["cartao"], fg=self.cores["texto"], relief="flat",
                               font=(estilo.FONTE, 9), wrap="word", padx=12, pady=8, cursor="arrow")
        self.detalhe.pack(side="left", fill="both", expand=True)

    def _rodape(self, corpo):
        barra = ttk.Frame(corpo)
        barra.pack(side="bottom", fill="x", pady=(8, 0))
        self.mensagem = ttk.Label(barra, text="", style="Mudo.TLabel")
        self.mensagem.pack(side="left", fill="x")
        self.progresso = ttk.Progressbar(barra, length=200, mode="determinate")

    # ---- lista -------------------------------------------------------------
    def mostrar(self, resultado):
        self.resultado = resultado
        self._preencher()

    def filtrar_por(self, situacao):
        self.filtro = "" if self.filtro == situacao else situacao
        self._preencher()

    def _preencher(self):
        contagem = self.resultado.contagem()
        verificou = bool(self.resultado.itens)
        for situacao, rotulo in self.contadores.items():
            rotulo.configure(text=str(contagem[situacao]) if verificou else "–")
            marcado = self.filtro == situacao
            self.quadros_de_contagem[situacao].configure(
                highlightbackground=self.cores["destaque" if marcado else "borda"],
                highlightthickness=2 if marcado else 1)
        self.lista.delete(*self.lista.get_children())
        self._por_linha = {}
        procurado = self.busca.get().strip().lower()
        for item in self.resultado.itens:
            if (self.filtro and item.situacao != self.filtro) or procurado not in item.nome.lower():
                continue
            ramo = item.estado.ramo if item.estado else ""
            linha = self.lista.insert("", "end", tags=(item.situacao,),
                                      values=(item.nome, servico.SITUACOES[item.situacao], ramo, item.detalhe))
            self._por_linha[linha] = item
        if self._por_linha:
            self.vazio.place_forget()
        else:
            self.vazio.configure(text="Nada neste filtro." if verificou else "Clique em Verificar para começar.")
            self.vazio.place(relx=0.5, rely=0.5, anchor="center")
        consulta = self.resultado.consulta
        conta = self.cfg["github"]["usuario"] or "conta do GitHub CLI"
        if consulta:
            conta = f"{consulta.usuario} — {'com repositórios privados' if consulta.modo == 'login' else 'somente públicos'}"
        self.subtitulo.configure(text=f"{conta}   ·   {os.path.normpath(self.cfg['pasta_projetos'])}")
        self._selecionou()

    def selecionados(self):
        return [self._por_linha[i] for i in self.lista.selection() if i in self._por_linha]

    def alvos(self, situacao):
        """A seleção, ou, sem seleção, tudo que está nessa situação."""
        base = self.selecionados() or self.resultado.itens
        return [i for i in base if i.situacao == situacao]

    def _selecionou(self):
        itens = self.selecionados()
        linhas = []
        if len(itens) == 1:
            item = itens[0]
            e = item.estado
            linhas.append(f"{item.nome} — {servico.SITUACOES[item.situacao]}. {item.detalhe}")
            if e:
                linhas.append(os.path.normpath(e.caminho))
                linhas.append(f"Último commit: {e.ultimo}")
                if e.modificados:
                    linhas.append("Sem commit: " + ", ".join(e.modificados[:30]))
                if e.novos:
                    linhas.append("Novos: " + ", ".join(e.novos[:30]))
            else:
                linhas.append(item.repo.url_web)
                linhas.append("Será clonado em " + github.destino_do_clone(self.cfg, item.repo))
        elif itens:
            linhas.append(f"{len(itens)} projetos selecionados.")
        else:
            linhas.append("Selecione um projeto para ver os detalhes. Sem seleção, os botões agem sobre todos.")
        self.detalhe.configure(state="normal")
        self.detalhe.delete("1.0", "end")
        self.detalhe.insert("1.0", "\n".join(linhas))
        self.detalhe.configure(state="disabled")
        self._botoes()

    def _botoes(self):
        def ligar(botao, sim):
            botao.state(["!disabled"] if sim and not self.ocupada else ["disabled"])

        ligar(self.botoes["verificar"], True)
        for nome, situacao in ACOES.items():
            ligar(self.botoes[nome], self.alvos(situacao))
        ligar(self.botoes["commit"], self.com_alteracoes())
        ligar(self.botoes["relatorio"], self.resultado.itens)
        ligar(self.botao_config, True)
        um = self.selecionados()
        ligar(self.botao_pasta, len(um) == 1 and um[0].estado)
        ligar(self.botao_web, len(um) == 1 and self._endereco(um[0]))

    # ---- trabalho em segundo plano -----------------------------------------
    def executar(self, mensagem, trabalho, depois):
        """Roda `trabalho(progresso)` fora da janela e entrega o resultado a `depois`."""
        if self.ocupada:
            return
        self.ocupada = True
        self.mensagem.configure(text=mensagem)
        self.progresso.configure(value=0)
        self.progresso.pack(side="right")
        self._botoes()

        def rodar():
            try:
                valor = trabalho(lambda feito, total: self.fila.put(("andamento", (feito, total))))
                self.fila.put(("pronto", valor))
            except Exception as erro:  # qualquer falha precisa chegar à tela
                self.fila.put(("falhou", erro))

        threading.Thread(target=rodar, daemon=True).start()
        self.raiz.after(60, self._acompanhar, depois)

    def _acompanhar(self, depois):
        while not self.fila.empty():
            tipo, valor = self.fila.get()
            if tipo == "andamento":
                feito, total = valor
                self.progresso.configure(maximum=max(total, 1), value=feito)
                continue
            self.ocupada = False
            self.progresso.pack_forget()
            self.mensagem.configure(text="")
            self._botoes()
            if tipo == "falhou":
                messagebox.showerror("TechSync", f"A operação falhou: {valor}", parent=self.raiz)
            else:
                depois(valor)
            return
        self.raiz.after(60, self._acompanhar, depois)

    # ---- ações -------------------------------------------------------------
    def verificar(self, depois_disso=""):
        cfg = self.cfg

        def pronto(resultado):
            self.mostrar(resultado)
            hora = f"Verificado às {dt.datetime.now():%H:%M}."
            self.mensagem.configure(text="  ".join(t for t in (depois_disso, hora, resultado.aviso) if t))

        self.executar("Consultando as pastas e o GitHub…",
                      lambda progresso: servico.verificar(cfg, progresso=progresso), pronto)

    def _relatar(self, verbo, feitos):
        falhas = [f for f in feitos if not f.ok]
        resumo = f"{verbo}: {len(feitos) - len(falhas)} de {len(feitos)}."
        if falhas:
            messagebox.showwarning("TechSync", resumo + "\n\n" + "\n".join(
                f"• {f.nome}: {f.mensagem}" for f in falhas[:12]), parent=self.raiz)
        self.verificar(depois_disso=resumo)

    def atualizar(self):
        alvos = self.alvos("atrasado")
        if alvos and messagebox.askyesno(
                "Atualizar", f"Baixar as novidades de {len(alvos)} projeto(s)?\n\nSó avança o que não tem "
                "alterações pendentes; nada é apagado.", parent=self.raiz):
            self.executar("Atualizando…", lambda p: servico.atualizar(alvos, p),
                          lambda feitos: self._relatar("Atualizados", feitos))

    def clonar(self):
        alvos = self.alvos("nao_clonado")
        if not alvos:
            return
        nomes = "\n".join("• " + i.repo.completo for i in alvos[:15])
        if len(alvos) > 15:
            nomes += f"\n… e mais {len(alvos) - 15}"
        destino = os.path.dirname(github.destino_do_clone(self.cfg, alvos[0].repo))
        if messagebox.askyesno("Clonar", f"Clonar {len(alvos)} repositório(s) em\n{destino}?\n\n{nomes}",
                               parent=self.raiz):
            cfg = self.cfg
            self.executar("Clonando…", lambda p: servico.clonar(cfg, alvos, p),
                          lambda feitos: self._relatar("Clonados", feitos))

    def enviar(self):
        alvos = self.alvos("a_enviar")
        if alvos:
            self.executar("Preparando o envio…", lambda _p: servico.previas(alvos), self._confirmar_envio)

    def _confirmar_envio(self, previas):
        if not previas:
            messagebox.showinfo("Enviar", "Nada para enviar. Verifique novamente.", parent=self.raiz)
            return
        cfg = self.cfg
        tela = envio.ConfirmarEnvio(self.raiz, previas, self.cores, cfg["bloquear_envio_de_executaveis"])
        self._modal(tela)
        if tela.confirmados:
            confirmados = tela.confirmados
            self.executar("Enviando…", lambda p: servico.enviar(cfg, confirmados, p),
                          lambda feitos: self._relatar("Enviados", feitos))

    def com_alteracoes(self):
        return [i for i in self.selecionados() or self.resultado.itens if servico.tem_alteracoes(i)]

    def commitar(self):
        alvos = self.com_alteracoes()
        if not alvos or self.ocupada:
            return
        if len(alvos) > 1:
            messagebox.showinfo("Commit", "Selecione um único projeto na lista.\n\n" + commit.AVISO,
                                parent=self.raiz)
            return
        alvo = alvos[0]
        self.executar("Lendo as alterações…", lambda _p: servico.preparar_commit(alvo),
                      lambda rascunho: self._tela_de_commit(alvo, rascunho))

    def _tela_de_commit(self, alvo, rascunho):
        if rascunho.motivo:
            messagebox.showwarning("Commit", f"{alvo.nome}: {rascunho.motivo}", parent=self.raiz)
            return
        cfg, pasta = self.cfg, rascunho.estado.caminho
        agora = servico.Item(alvo.nome, alvo.situacao, alvo.detalhe, estado=rascunho.estado)
        tela = commit.TelaDeCommit(
            self.raiz, agora, rascunho.alteracoes, rascunho.autor, self.cores,
            cfg["bloquear_envio_de_executaveis"], lambda a: nucleo.diferenca(pasta, a),
            self.rascunhos.get(pasta, ""))
        self._modal(tela)
        self.rascunhos[pasta] = tela.rascunho
        if not tela.confirmado:
            return
        escolhidos, mensagem = tela.confirmado

        def pronto(feito):
            if not feito.ok:
                messagebox.showwarning("Commit", f"O commit não foi feito.\n\n{feito.mensagem}", parent=self.raiz)
                self.verificar()
                return
            self.rascunhos.pop(pasta, None)
            proximo = " Use Enviar… para mandar ao GitHub." if agora.estado.remoto else ""
            self.verificar(depois_disso=f"Commit {feito.mensagem} feito em {feito.nome}.{proximo}")

        self.executar("Fazendo o commit…", lambda _p: servico.commitar(cfg, agora, escolhidos, mensagem), pronto)

    def salvar_relatorio(self):
        destino = filedialog.asksaveasfilename(
            parent=self.raiz, defaultextension=".md", filetypes=[("Markdown", "*.md")],
            initialfile=f"techsync_{dt.datetime.now():%Y-%m-%d_%H%M}.md")
        if not destino:
            return
        cfg, resultado = self.cfg, self.resultado

        def gravar(_p):
            texto = servico.relatorio_em_texto(cfg, resultado)
            with open(destino, "w", encoding="utf-8") as f:
                f.write(texto)

        self.executar("Gerando o relatório…", gravar,
                      lambda _v: self.mensagem.configure(text="Relatório salvo em " + destino))

    def _modal(self, tela):
        tela.transient(self.raiz)
        estilo.barra_de_titulo(tela, self.cores)
        tela.wait_visibility()
        tela.grab_set()
        self.raiz.wait_window(tela)

    def configurar(self):
        if self.ocupada:
            return
        tela = configuracao.TelaConfiguracao(self.raiz, self.cfg, self.arquivo, self.cores)
        self._modal(tela)
        if tela.resultado:
            self.cfg, self.filtro = tela.resultado, ""
            self.resultado = servico.Resultado()
            self._desenhar()
            self.verificar()

    def _endereco(self, item):
        if item.repo:
            return item.repo.url_web
        chave = github.chave(item.estado.remoto) if item.estado else ""
        return f"https://github.com/{chave}" if chave else ""

    def abrir_selecionado(self):
        itens = self.selecionados()
        if len(itens) == 1 and itens[0].estado and os.path.isdir(itens[0].estado.caminho):
            abrir_pasta(itens[0].estado.caminho)

    def abrir_no_github(self):
        itens = self.selecionados()
        if len(itens) == 1 and self._endereco(itens[0]):
            webbrowser.open(self._endereco(itens[0]))

    def _abrir_menu(self, botao):
        try:
            self.menu_ajuda.tk_popup(botao.winfo_rootx(), botao.winfo_rooty() + botao.winfo_height())
        finally:
            self.menu_ajuda.grab_release()

    def ajuda(self, chave=""):
        if self.tela_de_ajuda is None or not self.tela_de_ajuda.winfo_exists():
            self.tela_de_ajuda = ajuda.JanelaDeAjuda(self.raiz, self.cores, chave)
            estilo.barra_de_titulo(self.tela_de_ajuda, self.cores)
        else:
            if chave:
                self.tela_de_ajuda.mostrar(chave)
            self.tela_de_ajuda.deiconify()
            self.tela_de_ajuda.lift()

    def sobre(self):
        messagebox.showinfo(
            "Sobre o TechSync",
            f"TechSync {__version__} — licença Apache 2.0\nCriado por {__autor__}\n\nMantém os projetos do GitHub em dia com este computador.\n\n"
            "Baixa somente por avanço rápido, commita só o que você marcar, envia só com a sua confirmação "
            "e nunca força, faz merge ou apaga arquivos.\nNão pede nem guarda senhas.\n\n"
            f"Configuração: {self.arquivo}", parent=self.raiz)
