# -*- coding: utf-8 -*-
"""Abre o programa: identifica na barra de tarefas, carrega a configuração e mostra a janela."""
import copy
import os
import shutil
import tkinter as tk
from tkinter import messagebox

from .. import config
from . import configuracao, estilo, janela


def _carregar(raiz, arquivo):
    try:
        return config.carregar(arquivo)
    except config.ErroConfig as erro:
        if not messagebox.askyesno("TechSync", f"A configuração está com problema:\n{erro}\n\n"
                                   "Guardar uma cópia e configurar de novo?", parent=raiz):
            raise SystemExit(1)
        shutil.copyfile(arquivo, arquivo + ".com-problema")
        return None


def main():
    estilo.limpar_tcl_herdado()
    estilo.identificar_no_windows()
    raiz = tk.Tk()
    raiz.withdraw()
    estilo.aplicar_icone(raiz)
    arquivo = config.caminho_padrao()
    cfg = _carregar(raiz, arquivo)
    if cfg is None or config.pendencias(cfg):
        inicial = copy.deepcopy(cfg) if cfg else config.padrao()
        cores = estilo.paleta(inicial["tema"])
        estilo.aplicar_tema(raiz, cores)
        tela = configuracao.TelaConfiguracao(raiz, inicial, os.path.abspath(arquivo), cores, primeira=True)
        estilo.barra_de_titulo(tela, cores)
        raiz.wait_window(tela)
        if not tela.resultado:
            raiz.destroy()
            return
        cfg = tela.resultado
    app = janela.Janela(raiz, cfg, arquivo)
    raiz.deiconify()
    estilo.barra_de_titulo(raiz, app.cores)
    raiz.after(300, app.verificar)
    raiz.mainloop()
