# -*- coding: utf-8 -*-
"""Gera o ícone e a logo do TechSync em assets/. Só para desenvolvimento: precisa do Pillow.

    py -3.9 tools/gerar_logo.py
"""
import math
import os

from PIL import Image, ImageDraw

ESCURO, CLARO, BRANCO = (65, 96, 64), (116, 146, 58), (255, 255, 255)
E = 4  # superamostragem
T = 256 * E
ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def _seta(d, raio, inicio, fim, cor, largura):
    c, r = T / 2, raio * E
    d.arc([c - r, c - r, c + r, c + r], inicio, fim, fill=cor, width=largura * E)
    a = math.radians(fim)
    meio = r - largura * E / 2
    px, py = c + meio * math.cos(a), c + meio * math.sin(a)
    tx, ty, nx, ny = -math.sin(a), math.cos(a), math.cos(a), math.sin(a)
    h = largura * 1.25 * E
    d.polygon([(px + tx * h * 1.35, py + ty * h * 1.35), (px + nx * h, py + ny * h),
               (px - nx * h, py - ny * h)], fill=cor)


def desenhar(simples=False):
    """Duas setas de sincronia em volta de curvas de nível. `simples` é a versão para 16 a 24 px."""
    im = Image.new("RGBA", (T, T), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, T - 1, T - 1], radius=56 * E, fill=ESCURO)
    c = T / 2
    raio, largura = (104, 34) if simples else (92, 20)
    _seta(d, raio, 200, 318 if simples else 320, BRANCO, largura)
    _seta(d, raio, 20, 138 if simples else 140, CLARO, largura)
    if simples:
        d.ellipse([c - 36 * E, c - 28 * E, c + 36 * E, c + 28 * E], fill=CLARO)
    else:
        for i, (rx, ry) in enumerate(((46, 34), (30, 21), (14, 9))):
            d.ellipse([c - rx * E, c - ry * E, c + rx * E, c + ry * E],
                      outline=BRANCO if i % 2 else CLARO, width=7 * E)
    return im


def main():
    os.makedirs(ASSETS, exist_ok=True)
    cheia, simples = desenhar(), desenhar(simples=True)
    tamanhos = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    imagens = [(simples if t <= 24 else cheia).resize((t, t), Image.LANCZOS) for t in tamanhos]
    imagens[-1].save(os.path.join(ASSETS, "techsync.ico"), sizes=[(t, t) for t in tamanhos],
                     append_images=imagens[:-1])
    for t in (48, 96, 256):
        cheia.resize((t, t), Image.LANCZOS).save(os.path.join(ASSETS, f"techsync_{t}.png"))
    print("Gerado em", ASSETS)


if __name__ == "__main__":
    main()
