# -*- coding: utf-8 -*-
"""Tela de commit: um projeto por vez, só os arquivos marcados, com a diferença à vista."""
import tkinter as tk
from tkinter import ttk

from . import estilo

AVISO = ("Os commits são feitos um por vez: um projeto, um assunto, uma mensagem. De preferência, faça o commit "
         "no VS Code (ou na ferramenta em que você está desenvolvendo), onde dá para testar e rever o código "
         "antes. Use esta tela para ajustes simples.")
MARCADO, DESMARCADO, BLOQUEADO = "✔", "☐", "✕"


class TelaDeCommit(tk.Toplevel):
    def __init__(self, mestre, item, alteracoes, autor, cores, bloquear_executaveis, diferenca, rascunho=""):
        super().__init__(mestre)
        self.item, self.cores, self._diferenca = item, cores, diferenca
        self.bloquear = bloquear_executaveis
        self.por_nome = {a.caminho: a for a in alteracoes}
        self.marcadas = {a.caminho for a in alteracoes if a.marcado}
        self.confirmado = None
        self.rascunho = rascunho
        self._suspeitos_vistos = set()
        self.title("TechSync — commit em " + item.nome)
        self.configure(bg=cores["fundo"])
        self.geometry("940x660")
        self.minsize(760, 560)
        self.ciente = tk.BooleanVar(self, False)
        self._montar(autor, rascunho)
        for nome in self.por_nome:
            self._linha(nome)
        if self.por_nome:
            self.lista.selection_set(next(iter(self.por_nome)))
            self.ver(next(iter(self.por_nome)))
        self.liberar()
        self.protocol("WM_DELETE_WINDOW", self.fechar)
        self.bind("<Escape>", lambda _e: self.fechar())

    # ---- desenho -----------------------------------------------------------
    def _texto(self, mestre, **kw):
        c = self.cores
        return tk.Text(mestre, bg=c["cartao"], fg=c["texto"], insertbackground=c["texto"], relief="flat",
                       padx=10, pady=8, **kw)

    def _montar(self, autor, rascunho):
        c = self.cores
        corpo = ttk.Frame(self, padding=14)
        corpo.pack(fill="both", expand=True)
        ramo = self.item.estado.ramo
        ttk.Label(corpo, text=f"{self.item.nome}  ·  ramo {ramo}", font=(estilo.FONTE, 13, "bold")).pack(anchor="w")
        faixa = tk.Frame(corpo, bg=c["suave"])
        faixa.pack(fill="x", pady=(8, 0))
        self.aviso = tk.Label(faixa, text=AVISO, bg=c["suave"], fg=c["texto"], justify="left", anchor="w",
                              font=(estilo.FONTE, 9), wraplength=880, padx=10, pady=8)
        self.aviso.pack(fill="x")
        self.aviso.bind("<Configure>", lambda e: self.aviso.configure(wraplength=max(e.width - 24, 200)))

        rodape = ttk.Frame(corpo)
        rodape.pack(side="bottom", fill="x", pady=(10, 0))
        self.botao = ttk.Button(rodape, text="Commit", style="Accent.TButton", command=self.confirmar)
        self.botao.pack(side="right")
        ttk.Button(rodape, text="Cancelar", command=self.fechar).pack(side="right", padx=8)
        nome, email = autor
        self.autor = ttk.Label(rodape, style="Mudo.TLabel", justify="left",
                               text=f"Autor: {nome} <{email}>\nFica gravado no histórico, visível a quem tiver "
                                    "acesso ao repositório.")
        self.autor.pack(side="left")

        self.caixa_ciente = ttk.Checkbutton(corpo, variable=self.ciente, command=self.liberar)

        escrita = estilo.cartao(corpo, c)
        escrita.pack(side="bottom", fill="x", pady=(4, 0))
        self.mensagem = self._texto(escrita, height=3, font=(estilo.FONTE, 10), wrap="word", undo=True)
        self.mensagem.pack(fill="x")
        self.mensagem.insert("1.0", rascunho)
        self.mensagem.bind("<KeyRelease>", lambda _e: self.liberar())
        self.mensagem.bind("<<Paste>>", lambda _e: self.after_idle(self.liberar))
        self.titulo_da_mensagem = ttk.Label(corpo, text="Mensagem do commit (o que mudou e por quê)",
                                            style="Mudo.TLabel")
        self.titulo_da_mensagem.pack(side="bottom", anchor="w", pady=(10, 0))

        meio = ttk.PanedWindow(corpo, orient="vertical")
        meio.pack(fill="both", expand=True, pady=(10, 0))
        cima = estilo.cartao(meio, c)
        self.lista = ttk.Treeview(cima, columns=("marca", "tipo", "arquivo"), show="headings", height=7,
                                  selectmode="browse")
        for coluna, titulo, largura, estica in (("marca", "", 40, False), ("tipo", "TIPO", 110, False),
                                                ("arquivo", "ARQUIVO (clique no quadrado para marcar)", 600, True)):
            self.lista.heading(coluna, text=titulo, anchor="w")
            self.lista.column(coluna, width=largura, stretch=estica, anchor="w")
        self.lista.tag_configure("alerta", foreground=c["alerta"])
        self.lista.tag_configure("erro", foreground=c["erro"])
        barra = ttk.Scrollbar(cima, command=self.lista.yview)
        self.lista.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<Button-1>", self._clicou)
        self.lista.bind("<space>", lambda _e: [self.alternar(n) for n in self.lista.selection()])
        self.lista.bind("<<TreeviewSelect>>", lambda _e: [self.ver(n) for n in self.lista.selection()])
        meio.add(cima, weight=1)

        baixo = estilo.cartao(meio, c)
        self.diferenca = self._texto(baixo, height=8, font=("Consolas", 9), wrap="none")
        rolagem = ttk.Scrollbar(baixo, command=self.diferenca.yview)
        self.diferenca.configure(yscrollcommand=rolagem.set)
        rolagem.pack(side="right", fill="y")
        self.diferenca.pack(fill="both", expand=True)
        self.diferenca.tag_configure("entrou", foreground=c["sucesso"])
        self.diferenca.tag_configure("saiu", foreground=c["erro"])
        self.diferenca.tag_configure("onde", foreground=c["info"])
        meio.add(baixo, weight=2)

    def _impedido(self, a):
        return bool(a.bloqueio) or (self.bloquear and a.executavel)

    def _linha(self, nome):
        a = self.por_nome[nome]
        marca = BLOQUEADO if self._impedido(a) else MARCADO if nome in self.marcadas else DESMARCADO
        rotulo, etiqueta = nome, ""
        if a.antigo:
            rotulo = f"{a.antigo} → {nome}"
        if a.bloqueio:
            rotulo, etiqueta = f"{rotulo}  —  {a.bloqueio}", "erro"
        elif a.executavel:
            rotulo, etiqueta = rotulo + "  —  executável ou instalador", "erro" if self.bloquear else "alerta"
        elif a.suspeito:
            rotulo, etiqueta = rotulo + "  —  parece conter senha ou chave", "alerta"
        valores = (marca, a.tipo, rotulo)
        if self.lista.exists(nome):
            self.lista.item(nome, values=valores)
        else:
            self.lista.insert("", "end", iid=nome, values=valores, tags=(etiqueta,))

    # ---- ações -------------------------------------------------------------
    def _clicou(self, evento):
        linha = self.lista.identify_row(evento.y)
        if linha and self.lista.identify_column(evento.x) == "#1":
            self.alternar(linha)

    def alternar(self, nome):
        if self._impedido(self.por_nome[nome]):
            return
        self.marcadas.symmetric_difference_update({nome})
        self._linha(nome)
        self.liberar()

    def ver(self, nome):
        self.diferenca.configure(state="normal")
        self.diferenca.delete("1.0", "end")
        for linha in self._diferenca(self.por_nome[nome]).split("\n"):
            etiqueta = {"+": "entrou", "-": "saiu", "@": "onde"}.get(linha[:1], "")
            self.diferenca.insert("end", linha + "\n", etiqueta)
        self.diferenca.configure(state="disabled")

    def escolhidos(self):
        return [a for nome, a in self.por_nome.items() if nome in self.marcadas]

    def _ressalvas(self):
        texto = []
        atras = self.item.estado.atras
        if atras:
            texto.append(f"há {atras} commit(s) no GitHub não baixados: commitar agora faz o histórico divergir")
        if any(a.suspeito for a in self.escolhidos()):
            texto.append("conferi os arquivos com cara de senha ou chave")
        return texto

    def liberar(self):
        suspeitos = {a.caminho for a in self.escolhidos() if a.suspeito}
        if suspeitos - self._suspeitos_vistos:
            self.ciente.set(False)  # arquivo novo na lista de risco pede nova conferência
        self._suspeitos_vistos = suspeitos
        ressalvas = self._ressalvas()
        if ressalvas:
            self.caixa_ciente.configure(text="Ciente: " + ";\n".join(ressalvas))
            self.caixa_ciente.pack(side="bottom", anchor="w", pady=(8, 0), before=self.titulo_da_mensagem)
        else:
            self.caixa_ciente.pack_forget()
        quantos = len(self.escolhidos())
        pronto = quantos and self.mensagem.get("1.0", "end").strip() and (self.ciente.get() or not ressalvas)
        self.botao.configure(text=f"Commit de {quantos} arquivo(s)")
        self.botao.state(["!disabled"] if pronto else ["disabled"])

    def confirmar(self):
        self.liberar()
        if self.botao.instate(["!disabled"]):
            self.rascunho = self.mensagem.get("1.0", "end").strip()
            self.confirmado = (self.escolhidos(), self.rascunho)
            self.destroy()

    def fechar(self):
        self.rascunho = self.mensagem.get("1.0", "end").strip()
        self.destroy()
