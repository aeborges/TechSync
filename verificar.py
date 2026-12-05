# -*- coding: utf-8 -*-
"""Só leitura dos projetos: gera um relatório na pasta da configuração.

    python verificar.py                 # consulta o GitHub
    python verificar.py --sem-rede      # não consulta o GitHub
"""
import argparse
import datetime as dt
import os

from techsync import github, relatorio, terminal


def main(argv=None):
    terminal.preparar_saida()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sem-rede", action="store_true")
    a = ap.parse_args(argv)
    cfg = terminal.ler_config()
    buscar = not a.sem_rede
    local = relatorio.coletar(cfg["pasta_projetos"], cfg, buscar)
    dropbox = relatorio.coletar(cfg["pasta_dropbox"], cfg, buscar)
    consulta = None
    if buscar:
        try:
            consulta = github.listar(cfg)
        except github.ErroGitHub as erro:
            print("GitHub:", erro)
    texto = relatorio.montar(relatorio.pastas(cfg), cfg, local, dropbox, consulta)
    pasta = terminal.pasta_de_relatorios()
    os.makedirs(pasta, exist_ok=True)
    destino = os.path.join(pasta, f"{dt.datetime.now():%Y-%m-%d_%H%M%S}.md")
    with open(destino, "w", encoding="utf-8") as f:
        f.write(texto)
    print(texto)
    print("Relatório salvo em", destino)


if __name__ == "__main__":
    main()
