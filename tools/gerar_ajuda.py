# -*- coding: utf-8 -*-
"""Refaz as imagens da ajuda (assets/ajuda). Só no Windows e com o Pillow: py -3.9 tools/gerar_ajuda.py

Todos os dados são fictícios e cada imagem é pedida à própria janela do TechSync (PrintWindow): nada da
configuração, das pastas ou do restante da tela de quem gera vai parar nas imagens."""
import ctypes
import os
import sys
import time
import tkinter as tk
from ctypes import wintypes

from PIL import Image

RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, RAIZ)

from techsync import config, github, nucleo, servico  # noqa: E402
from techsync.gui import commit, configuracao, envio, estilo, janela  # noqa: E402

DESTINO = os.path.join(RAIZ, "assets", "ajuda")
PROJETOS = r"C:\Projetos"
ARQUIVO = r"C:\Users\ana\AppData\Roaming\TechSync\config.json"
user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32


class CABECALHO(ctypes.Structure):
    _fields_ = [("tamanho", wintypes.DWORD), ("largura", ctypes.c_long), ("altura", ctypes.c_long),
                ("planos", wintypes.WORD), ("bits", wintypes.WORD), ("compressao", wintypes.DWORD),
                ("resto", wintypes.DWORD * 5)]


for funcao, retorno, argumentos in (
        (user32.GetDC, wintypes.HDC, [wintypes.HWND]), (user32.ReleaseDC, ctypes.c_int, [wintypes.HWND, wintypes.HDC]),
        (user32.GetParent, wintypes.HWND, [wintypes.HWND]),
        (user32.PrintWindow, wintypes.BOOL, [wintypes.HWND, wintypes.HDC, wintypes.UINT]),
        (user32.GetClientRect, wintypes.BOOL, [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]),
        (gdi32.CreateCompatibleDC, wintypes.HDC, [wintypes.HDC]),
        (gdi32.CreateCompatibleBitmap, wintypes.HBITMAP, [wintypes.HDC, ctypes.c_int, ctypes.c_int]),
        (gdi32.SelectObject, wintypes.HGDIOBJ, [wintypes.HDC, wintypes.HGDIOBJ]),
        (gdi32.DeleteObject, wintypes.BOOL, [wintypes.HGDIOBJ]), (gdi32.DeleteDC, wintypes.BOOL, [wintypes.HDC]),
        (gdi32.GetDIBits, ctypes.c_int, [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                                         ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT])):
    funcao.restype, funcao.argtypes = retorno, argumentos


def fotografar(tela, nome):
    for _ in range(20):
        tela.update()
        time.sleep(0.03)
    alca = user32.GetParent(tela.winfo_id())
    area = wintypes.RECT()
    user32.GetClientRect(alca, ctypes.byref(area))
    largura, altura = area.right, area.bottom
    da_tela = user32.GetDC(None)
    memoria = gdi32.CreateCompatibleDC(da_tela)
    mapa = gdi32.CreateCompatibleBitmap(da_tela, largura, altura)
    anterior = gdi32.SelectObject(memoria, mapa)
    ok = user32.PrintWindow(alca, memoria, 3)  # só o interior, com o conteúdo desenhado pelo DWM
    gdi32.SelectObject(memoria, anterior)
    cabecalho = CABECALHO(ctypes.sizeof(CABECALHO), largura, -altura, 1, 32, 0)
    pontos = ctypes.create_string_buffer(largura * altura * 4)
    linhas = gdi32.GetDIBits(memoria, mapa, 0, altura, pontos, ctypes.byref(cabecalho), 0)
    gdi32.DeleteObject(mapa)
    gdi32.DeleteDC(memoria)
    user32.ReleaseDC(None, da_tela)
    if not ok or linhas != altura:
        raise SystemExit("não foi possível fotografar " + nome)
    imagem = Image.frombuffer("RGB", (largura, altura), pontos.raw, "raw", "BGRX", 0, 1)
    imagem.convert("P", palette=Image.ADAPTIVE, colors=256).save(os.path.join(DESTINO, nome), optimize=True)
    print(nome, imagem.size)


def projeto(nome, situacao, detalhe, **estado):
    base = {"remoto": f"git@github.com:ana/{nome}.git", "ramo": "main", "acompanha": "origin/main",
            "ultimo": "2026-03-10 1a2b3c4 ajusta o cálculo de frete"}
    base.update(estado)
    return servico.Item(nome, situacao, detalhe, estado=nucleo.Estado(os.path.join(PROJETOS, nome), **base))


def exemplo():
    loja = projeto("loja-virtual", "alteracoes", "2 sem commit; 1 novo(s)",
                   modificados=["src/frete.py", "README.md"], novos=["src/cupom.py"])
    itens = [
        projeto("blog", "atrasado", "3 commit(s) para baixar", atras=3),
        projeto("api-pedidos", "a_enviar", "1 commit(s) para enviar", a_frente=1),
        servico.Item("jogo-da-velha", "nao_clonado", "privado; último envio 2026-02-27",
                     repo=github.Repo("ana", "jogo-da-velha")),
        loja,
        projeto("agenda", "em_dia", ""),
        projeto("receitas", "em_dia", ""),
        projeto("portfolio", "em_dia", ""),
    ]
    return servico.Resultado(itens, github.Consulta("ana", "login")), loja


DIFERENCA = """diff --git a/src/frete.py b/src/frete.py
@@ -12,7 +12,9 @@ def calcular_frete(pedido):
     if pedido.peso <= 0:
         raise ValueError("peso inválido")
-    return pedido.peso * 4.5
+    valor = pedido.peso * 4.5
+    if pedido.total >= 200:
+        valor = 0
+    return valor
 """


def nova(raiz, titulo_cores, tela, tamanho=""):
    estilo.barra_de_titulo(tela, titulo_cores)
    if tamanho:
        tela.geometry(tamanho + "+40+40")
    return tela


def main():
    estilo.limpar_tcl_herdado()
    os.makedirs(DESTINO, exist_ok=True)
    cores = estilo.CLARO
    cfg = config.padrao()
    cfg.update(pasta_projetos=PROJETOS, tema="claro")
    cfg["github"]["usuario"] = "ana"
    raiz = tk.Tk()
    estilo.aplicar_icone(raiz)
    app = janela.Janela(raiz, cfg, ARQUIVO)
    resultado, loja = exemplo()
    app.mostrar(resultado)
    raiz.geometry("960x580+40+40")
    app.lista.selection_set(app.lista.get_children()[3])
    app.mensagem.configure(text="Verificado às 09:15.")
    fotografar(raiz, "principal.png")
    raiz.withdraw()

    alteracoes = [nucleo.Alteracao("src/frete.py", "modificado"), nucleo.Alteracao("README.md", "modificado"),
                  nucleo.Alteracao("src/cupom.py", "novo"), nucleo.Alteracao(".env", "novo")]
    tela = commit.TelaDeCommit(raiz, loja, alteracoes, ("Ana Exemplo", "ana@exemplo.com"), cores, True,
                               lambda a: DIFERENCA, "Frete grátis para pedidos a partir de R$ 200")
    tela.alternar("README.md")
    fotografar(nova(raiz, cores, tela, "900x640"), "commit.png")
    tela.destroy()

    api = resultado.itens[1]
    previa = nucleo.Previa("1a2b3c4", [("1a2b3c4", "valida o CEP antes de gravar o pedido")],
                           ["src/pedidos.py", "tests/test_pedidos.py"])
    tela = envio.ConfirmarEnvio(raiz, [(api, previa)], cores, True)
    fotografar(nova(raiz, cores, tela, "760x420"), "envio.png")
    tela.destroy()

    tela = configuracao.TelaConfiguracao(raiz, cfg, ARQUIVO, cores)
    nova(raiz, cores, tela)
    fotografar(tela, "configuracao.png")
    abas = [w for w in tela.winfo_children()[0].winfo_children() if w.winfo_class() == "TNotebook"][0]
    abas.select(1)
    fotografar(tela, "configuracao_avancado.png")
    raiz.destroy()


if __name__ == "__main__":
    main()
