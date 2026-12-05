# -*- coding: utf-8 -*-
"""Visual: tons de verde, cartões planos, Segoe UI, tema claro e escuro."""
import os
import sys
import tkinter as tk
from tkinter import ttk

FONTE = "Segoe UI"

RAIZ = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ASSETS = os.path.join(RAIZ, "assets")
ICONE_APP = os.path.join(ASSETS, "techsync.ico")
LOGO = os.path.join(ASSETS, "techsync_48.png")
LOGO_GRANDE = os.path.join(ASSETS, "techsync_96.png")

CLARO = {
    "fundo": "#F2F4EF", "cartao": "#FFFFFF", "texto": "#1E2620", "mudo": "#5C6760", "borda": "#D8DED3",
    "destaque": "#416040", "destaque_ativo": "#34502F", "sobre_destaque": "#FFFFFF", "suave": "#E6EDDD",
    "marca_a": "#416040", "marca_b": "#5C7A2A", "desligado": "#B7C2B3",
    "sucesso": "#1F7A4D", "alerta": "#94590A", "erro": "#B3261E", "info": "#1F6391",
}
ESCURO = {
    "fundo": "#151A16", "cartao": "#1E2520", "texto": "#E8EDE6", "mudo": "#A3AEA4", "borda": "#344036",
    "destaque": "#9DBF62", "destaque_ativo": "#B2D179", "sobre_destaque": "#14190F", "suave": "#2C3A29",
    "marca_a": "#CFE0C4", "marca_b": "#9DBF62", "desligado": "#4A5547",
    "sucesso": "#6FD09B", "alerta": "#F0B45A", "erro": "#FF9B93", "info": "#86C5F0",
}


def _windows_em_tema_escuro():
    try:
        import winreg
        caminho = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, caminho) as chave:
            return winreg.QueryValueEx(chave, "AppsUseLightTheme")[0] == 0
    except (ImportError, OSError):
        return False


def paleta(tema, sistema_escuro=_windows_em_tema_escuro):
    if tema == "escuro" or (tema == "sistema" and sistema_escuro()):
        return ESCURO
    return CLARO


def limpar_tcl_herdado(env=None, congelado=None):
    """Um programa empacotado que abra este deixa TCL_LIBRARY apontando para a pasta temporária dele."""
    env = os.environ if env is None else env
    congelado = getattr(sys, "frozen", False) if congelado is None else congelado
    if congelado:
        return
    for nome in ("TCL_LIBRARY", "TK_LIBRARY"):
        if "_MEI" in env.get(nome, ""):
            del env[nome]


def identificar_no_windows():
    """Faz a barra de tarefas mostrar o ícone do app, e não o do Python. Chamar antes de criar a janela.
    No .exe não precisa: o Windows já usa o ícone dele e o atalho fixado continua agrupando a janela."""
    if sys.platform != "win32" or getattr(sys, "frozen", False):
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("TechSync.App")
    except (AttributeError, OSError):
        pass


def aplicar_icone(janela):
    if os.path.isfile(ICONE_APP):
        try:
            janela.iconbitmap(default=ICONE_APP)
        except tk.TclError:
            pass


def barra_de_titulo(janela, cores):
    """Barra de título escura no Windows 10/11 quando o tema é escuro."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        janela.update_idletasks()
        alca = ctypes.windll.user32.GetParent(janela.winfo_id())
        valor = ctypes.c_int(1 if cores is ESCURO else 0)
        for atributo in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (novo e antigo)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(alca, atributo, ctypes.byref(valor), 4) == 0:
                # o Windows 10 só repinta a barra quando a janela perde e recupera o estado ativo
                for ativa in (0, 1):
                    ctypes.windll.user32.SendMessageW(alca, 0x0086, ativa, 0)  # WM_NCACTIVATE
                break
    except (AttributeError, OSError, tk.TclError):
        pass


def aplicar_tema(janela, cores):
    c = cores
    janela.configure(bg=c["fundo"])
    e = ttk.Style(janela)
    e.theme_use("clam")
    e.configure(".", background=c["fundo"], foreground=c["texto"], font=(FONTE, 9), bordercolor=c["borda"],
                lightcolor=c["cartao"], darkcolor=c["cartao"], troughcolor=c["fundo"],
                focuscolor=c["destaque"], insertcolor=c["texto"],
                selectbackground=c["destaque"], selectforeground=c["sobre_destaque"])
    e.configure("TFrame", background=c["fundo"])
    e.configure("TNotebook", background=c["fundo"], borderwidth=0, tabmargins=0,
                lightcolor=c["fundo"], darkcolor=c["fundo"], bordercolor=c["fundo"])
    e.configure("TNotebook.Tab", background=c["fundo"], foreground=c["mudo"], padding=(16, 6),
                lightcolor=c["fundo"], darkcolor=c["fundo"], bordercolor=c["borda"])
    e.map("TNotebook.Tab", background=[("selected", c["cartao"])], foreground=[("selected", c["texto"])],
          lightcolor=[("selected", c["destaque"])], padding=[("selected", (16, 6))],
          expand=[("selected", (0, 0, 0, 0))])
    e.configure("Card.TFrame", background=c["cartao"])
    e.configure("TLabel", background=c["fundo"], foreground=c["texto"])
    e.configure("Mudo.TLabel", background=c["fundo"], foreground=c["mudo"])
    e.configure("Card.TLabel", background=c["cartao"], foreground=c["texto"])
    e.configure("CardMudo.TLabel", background=c["cartao"], foreground=c["mudo"])
    e.configure("CardTitulo.TLabel", background=c["cartao"], foreground=c["texto"], font=(FONTE, 11, "bold"))

    e.configure("Accent.TButton", background=c["destaque"], foreground=c["sobre_destaque"],
                font=(FONTE, 9, "bold"), padding=(14, 7), borderwidth=0,
                lightcolor=c["destaque"], darkcolor=c["destaque"], bordercolor=c["destaque"])
    e.map("Accent.TButton",
          background=[("disabled", c["desligado"]), ("active", c["destaque_ativo"])],
          foreground=[("disabled", c["cartao"])])
    e.configure("TButton", background=c["cartao"], foreground=c["texto"], padding=(12, 6),
                lightcolor=c["cartao"], darkcolor=c["cartao"])
    e.map("TButton", background=[("active", c["suave"])], foreground=[("disabled", c["desligado"])])

    for nome in ("TCheckbutton", "TRadiobutton"):
        e.configure("Card." + nome, background=c["cartao"], foreground=c["texto"],
                    indicatorbackground=c["cartao"], indicatorforeground=c["destaque"])
        e.map("Card." + nome, background=[("active", c["cartao"])])
    for nome in ("TEntry", "TCombobox"):
        e.configure(nome, fieldbackground=c["cartao"], foreground=c["texto"], padding=4,
                    arrowcolor=c["texto"], background=c["cartao"])
    e.map("TCombobox", fieldbackground=[("readonly", c["cartao"])], foreground=[("readonly", c["texto"])],
          selectbackground=[("readonly", c["cartao"])], selectforeground=[("readonly", c["texto"])])
    janela.option_add("*TCombobox*Listbox.background", c["cartao"])
    janela.option_add("*TCombobox*Listbox.foreground", c["texto"])

    e.configure("Treeview", background=c["cartao"], fieldbackground=c["cartao"], foreground=c["texto"],
                rowheight=28, borderwidth=0)
    e.map("Treeview", background=[("selected", c["suave"])], foreground=[("selected", c["texto"])])
    e.configure("Treeview.Heading", background=c["fundo"], foreground=c["mudo"], font=(FONTE, 8, "bold"),
                relief="flat", padding=(8, 6))
    e.map("Treeview.Heading", background=[("active", c["suave"])])
    e.configure("TScrollbar", background=c["borda"], troughcolor=c["cartao"], borderwidth=0,
                arrowcolor=c["mudo"])
    e.configure("Horizontal.TProgressbar", background=c["destaque"], troughcolor=c["borda"], borderwidth=0,
                thickness=4)
    return e


def cartao(mestre, cores, **kw):
    """Quadro branco (ou escuro) com borda fina."""
    return tk.Frame(mestre, bg=cores["cartao"], highlightbackground=cores["borda"], highlightthickness=1, **kw)
