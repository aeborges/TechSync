# -*- coding: utf-8 -*-
"""O que os comandos de terminal têm em comum."""
import os
import sys

from . import config, nucleo


def preparar_saida():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def ler_config():
    """Configuração pronta para uso; sai com uma explicação se ainda não houver."""
    caminho = config.caminho_padrao()
    try:
        cfg = config.carregar(caminho)
    except config.ErroConfig as erro:
        raise SystemExit(f"Configuração inválida: {erro}")
    if cfg is None:
        raise SystemExit(f"Ainda não há configuração em {caminho}. Abra o TechSync para configurar.")
    faltam = config.pendencias(cfg)
    if faltam:
        raise SystemExit("Configuração incompleta: " + "; ".join(faltam))
    nucleo.confiar_em_outros_donos(cfg["confiar_em_pastas_de_outro_usuario"])
    return cfg


def pasta_de_relatorios():
    return os.path.join(os.path.dirname(os.path.abspath(config.caminho_padrao())), "relatorios")
