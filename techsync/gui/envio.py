# -*- coding: utf-8 -*-
"""Confirmação do envio: mostra os commits e arquivos antes de qualquer push."""
import tkinter as tk
from tkinter import ttk

from . import estilo


def texto_da_previa(item, previa, bloquear_executaveis):
    """(linhas, pode enviar)."""
    pode = not previa.erro and not (bloquear_executaveis and previa.executaveis)
    linhas = [(f"{item.nome}  →  {item.estado.acompanha}", "titulo")]
    if previa.erro:
        return linhas + [(previa.erro, "erro")], False
    if previa.executaveis:
        rotulo = "NÃO SERÁ ENVIADO — executáveis ou instaladores:" if bloquear_executaveis \
            else "Atenção — executáveis ou instaladores:"
        linhas += [(rotulo, "erro")] + [("    " + n, "erro") for n in previa.executaveis]
    if previa.suspeitos:
        linhas += [("Atenção — parecem conter senhas ou chaves:", "alerta")]
        linhas += [("    " + n, "alerta") for n in previa.suspeitos]
    linhas.append((f"{len(previa.commits)} commit(s):", "normal"))
    linhas += [(f"    {codigo}  {assunto}", "normal") for codigo, assunto in previa.commits]
    linhas.append((f"{len(previa.arquivos)} arquivo(s):", "normal"))
    linhas += [("    " + n, "mudo") for n in previa.arquivos[:200]]
    if len(previa.arquivos) > 200:
        linhas.append((f"    … e mais {len(previa.arquivos) - 200}", "mudo"))
    return linhas, pode


class ConfirmarEnvio(tk.Toplevel):
    def __init__(self, mestre, previas, cores, bloquear_executaveis):
        super().__init__(mestre)
        self.title("TechSync — confirmar envio")
        self.configure(bg=cores["fundo"])
        self.geometry("760x520")
        self.confirmados = []
        corpo = ttk.Frame(self, padding=14)
        corpo.pack(fill="both", expand=True)
        ttk.Label(corpo, text="Confira antes de enviar ao GitHub", font=(estilo.FONTE, 13, "bold")).pack(anchor="w")
        ttk.Label(corpo, text="Só vão os commits já feitos. Nada é forçado.", style="Mudo.TLabel").pack(anchor="w")

        rodape = ttk.Frame(corpo)
        rodape.pack(side="bottom", fill="x", pady=(10, 0))
        quadro = estilo.cartao(corpo, cores)
        quadro.pack(fill="both", expand=True, pady=(10, 0))
        texto = tk.Text(quadro, bg=cores["cartao"], fg=cores["texto"], relief="flat", font=("Consolas", 9),
                        wrap="none", padx=10, pady=8)
        barra = ttk.Scrollbar(quadro, command=texto.yview)
        texto.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        texto.pack(fill="both", expand=True)
        for etiqueta, cor in (("normal", "texto"), ("mudo", "mudo"), ("erro", "erro"), ("alerta", "alerta")):
            texto.tag_configure(etiqueta, foreground=cores[cor])
        texto.tag_configure("titulo", foreground=cores["marca_b"], font=(estilo.FONTE, 10, "bold"))

        liberados, suspeito = [], False
        for item, previa in previas:
            linhas, pode = texto_da_previa(item, previa, bloquear_executaveis)
            for linha, etiqueta in linhas:
                texto.insert("end", linha + "\n", etiqueta)
            texto.insert("end", "\n")
            if pode:
                liberados.append((item, previa))
                suspeito = suspeito or bool(previa.suspeitos)
        texto.configure(state="disabled")
        self.texto, self.liberados = texto, liberados

        self.ciente = tk.BooleanVar(self, not suspeito)
        self.botao = ttk.Button(rodape, text=f"Enviar {len(liberados)} projeto(s)", style="Accent.TButton",
                                command=self.confirmar)
        self.botao.pack(side="right")
        ttk.Button(rodape, text="Cancelar", command=self.destroy).pack(side="right", padx=8)
        if suspeito:
            ttk.Checkbutton(rodape, text="Conferi os arquivos apontados e quero enviá-los",
                            variable=self.ciente, command=self._liberar).pack(side="left")
        self._liberar()
        self.bind("<Escape>", lambda _e: self.destroy())

    def _liberar(self):
        self.botao.state(["!disabled"] if self.liberados and self.ciente.get() else ["disabled"])

    def confirmar(self):
        if self.liberados and self.ciente.get():
            self.confirmados = self.liberados
            self.destroy()
