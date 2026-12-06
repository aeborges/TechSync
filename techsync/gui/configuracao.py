# -*- coding: utf-8 -*-
"""Tela de primeira abertura e de configurações: lê e grava o .json."""
import copy
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .. import config, github
from . import ajuda, estilo

TEXTOS = ("usuario", "protocolo", "pasta_projetos", "destino_clones", "pastas_agrupadoras",
          "pasta_dropbox", "pasta_pendentes", "ignorar_repositorios", "ignorar_pastas", "tema")
MARCAS = ("incluir_arquivados", "bloquear_envio_de_executaveis", "confiar_em_pastas_de_outro_usuario")
DO_GITHUB = ("usuario", "protocolo", "incluir_arquivados")
LISTAS = ("pastas_agrupadoras", "ignorar_repositorios", "ignorar_pastas")


class TelaConfiguracao(tk.Toplevel):
    def __init__(self, mestre, cfg, arquivo, cores, primeira=False):
        super().__init__(mestre)
        self.cfg, self.arquivo, self.cores = copy.deepcopy(cfg), arquivo, cores
        self.resultado = None
        self.title("TechSync — primeira configuração" if primeira else "TechSync — configurações")
        self.configure(bg=cores["fundo"])
        self.resizable(False, False)
        self.campos = {}
        for nome in TEXTOS + MARCAS:
            origem = self.cfg["github"] if nome in DO_GITHUB else self.cfg
            valor = origem[nome]
            if nome in MARCAS:
                self.campos[nome] = tk.BooleanVar(self, valor)
            else:
                self.campos[nome] = tk.StringVar(self, ", ".join(valor) if nome in LISTAS else valor)
        self._montar_tela(primeira)
        self.bind("<Escape>", lambda _e: self.destroy())

    # ---- desenho -----------------------------------------------------------
    def _quadro(self, mestre, titulo):
        quadro = estilo.cartao(mestre, self.cores)
        quadro.pack(fill="x", pady=(0, 10))
        dentro = ttk.Frame(quadro, style="Card.TFrame", padding=12)
        dentro.pack(fill="x")
        dentro.columnconfigure(1, weight=1)
        ttk.Label(dentro, text=titulo, style="CardTitulo.TLabel").grid(row=0, column=0, columnspan=3,
                                                                       sticky="w", pady=(0, 6))
        return dentro

    def _linha(self, quadro, rotulo, controle, extra=None):
        n = quadro.grid_size()[1]
        ttk.Label(quadro, text=rotulo, style="Card.TLabel").grid(row=n, column=0, sticky="w", padx=(0, 10), pady=3)
        controle.grid(row=n, column=1, sticky="we", pady=3)
        if extra:
            extra.grid(row=n, column=2, padx=(6, 0), pady=3)

    def _nota(self, quadro, texto):
        rotulo = ttk.Label(quadro, text=texto, style="CardMudo.TLabel", wraplength=560, justify="left")
        rotulo.grid(row=quadro.grid_size()[1], column=0, columnspan=3, sticky="w", pady=(2, 0))
        return rotulo

    def _pasta(self, quadro, rotulo, nome):
        botao = ttk.Button(quadro, text="Escolher…", command=lambda: self._escolher(nome))
        self._linha(quadro, rotulo, ttk.Entry(quadro, textvariable=self.campos[nome], width=52), botao)

    def _marca(self, quadro, texto, nome):
        ttk.Checkbutton(quadro, text=texto, variable=self.campos[nome], style="Card.TCheckbutton").grid(
            row=quadro.grid_size()[1], column=0, columnspan=3, sticky="w", pady=2)

    def _montar_tela(self, primeira):
        corpo = ttk.Frame(self, padding=14)
        corpo.pack(fill="both", expand=True)
        if primeira:
            ttk.Label(corpo, text="Bem-vindo ao TechSync", font=(estilo.FONTE, 15, "bold")).pack(anchor="w")
            ttk.Label(corpo, text="Diga qual é a sua conta do GitHub e em que pasta ficam os projetos.",
                      style="Mudo.TLabel").pack(anchor="w", pady=(0, 10))
        abas = ttk.Notebook(corpo)
        basico = ttk.Frame(abas, padding=(0, 10, 0, 0))
        avancado = ttk.Frame(abas, padding=(0, 10, 0, 0))
        abas.add(basico, text="Essencial")
        abas.add(avancado, text="Avançado")
        abas.pack(fill="both", expand=True)

        q = self._quadro(basico, "Conta do GitHub")
        self.botao_acesso = ttk.Button(q, text="Testar acesso", command=self.testar_acesso)
        self._linha(q, "Usuário", ttk.Entry(q, textvariable=self.campos["usuario"]), self.botao_acesso)
        self.acesso = self._nota(q, "Em branco, usa a conta logada no GitHub CLI (rode `gh auth login` uma vez; "
                                    "é o que mostra os repositórios privados). Se preferir, escreva o seu usuário. "
                                    "Clique em Testar acesso: se o usuário estiver em branco, ele é preenchido. "
                                    "O TechSync não pede nem guarda senha.")
        self._linha(q, "Clonar por", ttk.Combobox(q, textvariable=self.campos["protocolo"], state="readonly",
                                                  values=config.PROTOCOLOS, width=8))
        self._marca(q, "Mostrar também repositórios arquivados", "incluir_arquivados")

        q = self._quadro(basico, "Neste computador")
        self._pasta(q, "Pasta dos projetos", "pasta_projetos")
        self._nota(q, "É a pasta que contém os seus projetos (ex.: C:\\PROG_IA). O TechSync procura os repositórios "
                      "dentro dela e das pastas que agrupam projetos.")
        self._linha(q, "Subpasta para novos clones", ttk.Entry(q, textvariable=self.campos["destino_clones"]),
                    ttk.Button(q, text="Escolher…", command=self._escolher_subpasta))
        self._nota(q, "Onde entram os projetos baixados do GitHub, dentro da pasta acima (ex.: TECHTERRA). "
                      "Em branco, vão direto para a própria pasta dos projetos.")
        self._linha(q, "Tema", ttk.Combobox(q, textvariable=self.campos["tema"], state="readonly",
                                            values=config.TEMAS, width=10))

        q = self._quadro(avancado, "Cópia no Dropbox ou em outra pasta (opcional)")
        self._pasta(q, "Pasta espelho", "pasta_dropbox")
        self._pasta(q, "Pasta de arquivos avulsos", "pasta_pendentes")
        self._nota(q, "Usadas só no relatório, para dizer onde está o mais novo.")

        q = self._quadro(avancado, "O que ignorar (separe por vírgula)")
        for rotulo, nome in (("Repositórios", "ignorar_repositorios"), ("Nomes de pasta", "ignorar_pastas"),
                             ("Pastas que agrupam projetos", "pastas_agrupadoras")):
            self._linha(q, rotulo, ttk.Entry(q, textvariable=self.campos[nome], width=52))

        q = self._quadro(avancado, "Segurança")
        self._marca(q, "Recusar commit e envio com executáveis ou instaladores", "bloquear_envio_de_executaveis")
        self._marca(q, "Confiar em pastas criadas por outro usuário do Windows", "confiar_em_pastas_de_outro_usuario")
        self._nota(q, "Ligue a segunda opção só se o Git reclamar de “dubious ownership” em pastas que são suas.")

        rodape = ttk.Frame(corpo)
        rodape.pack(fill="x", pady=(8, 0))
        ttk.Button(rodape, text="Salvar", style="Accent.TButton", command=self.salvar).pack(side="right")
        ttk.Button(rodape, text="Cancelar", command=self.destroy).pack(side="right", padx=8)
        ttk.Button(rodape, text="Ajuda", command=self.ajuda).pack(side="left", padx=(0, 10))
        ttk.Label(rodape, text=self.arquivo, style="Mudo.TLabel", wraplength=340).pack(side="left")

    # ---- ações -------------------------------------------------------------
    def _escolher(self, nome):
        pasta = filedialog.askdirectory(parent=self, initialdir=self.campos[nome].get() or None)
        if pasta:
            self.campos[nome].set(pasta)

    def _escolher_subpasta(self):
        base = self.campos["pasta_projetos"].get().strip()
        if not base or not os.path.isdir(base):
            messagebox.showinfo("Configuração", "Escolha primeiro a pasta dos projetos.", parent=self)
            return
        atual = os.path.join(base, self.campos["destino_clones"].get().strip())
        pasta = filedialog.askdirectory(parent=self, initialdir=atual if os.path.isdir(atual) else base,
                                        title="Subpasta para novos clones (a própria pasta dos projetos vale)")
        if not pasta:
            return
        rel = config.relativo_a(pasta, base)
        if config._sai_da_pasta(rel):
            messagebox.showerror("Configuração", "A subpasta precisa ficar dentro da pasta dos projetos.",
                                 parent=self)
            return
        self.campos["destino_clones"].set(rel)

    def ajuda(self):
        ajuda.JanelaDeAjuda(self, self.cores, "configurar")

    def montar(self):
        """A configuração que está na tela (ainda sem validar)."""
        cfg = copy.deepcopy(self.cfg)
        for nome, variavel in self.campos.items():
            valor = variavel.get()
            if nome not in MARCAS:
                valor = valor.strip()
            if nome in LISTAS:
                valor = [p.strip() for p in valor.split(",") if p.strip()]
            (cfg["github"] if nome in DO_GITHUB else cfg)[nome] = valor
        return cfg

    def salvar(self):
        try:
            cfg = config.normalizar(self.montar())
            faltam = config.pendencias(cfg)
            if faltam:
                raise config.ErroConfig("; ".join(faltam))
            config.salvar(cfg, self.arquivo)
        except (config.ErroConfig, OSError) as erro:
            messagebox.showerror("Configuração", str(erro), parent=self)
            return
        self.resultado = cfg
        self.destroy()

    def testar_acesso(self):
        try:
            cfg = config.normalizar(self.montar())
        except config.ErroConfig as erro:
            messagebox.showerror("Configuração", str(erro), parent=self)
            return
        self.botao_acesso.state(["disabled"])
        self.acesso.configure(text="Consultando o GitHub…")
        resposta, achado = [], []

        def consultar():
            try:
                c = github.listar(cfg)
                achado.append(c.usuario)
                alcance = "inclui os privados" if c.modo == "login" else "somente os públicos"
                resposta.append(f"{c.usuario}: {len(c.repos)} repositório(s), {alcance}. {c.aviso}")
            except Exception as erro:  # a mensagem vai para a tela
                resposta.append(str(erro))

        def conferir():
            if not resposta:
                self.after(150, conferir)
                return
            self.acesso.configure(text=resposta[0])
            if achado and achado[0] and not self.campos["usuario"].get().strip():
                self.campos["usuario"].set(achado[0])
            self.botao_acesso.state(["!disabled"])

        threading.Thread(target=consultar, daemon=True).start()
        self.after(150, conferir)
