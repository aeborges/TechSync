# -*- coding: utf-8 -*-
"""Atualiza as cópias atrasadas, somente por avanço rápido. Nunca faz commit, merge ou push.

    python sincronizar.py                          # só mostra o que faria (pasta local)
    python sincronizar.py --aplicar                # atualiza a pasta local
    python sincronizar.py --onde dropbox --aplicar # atualiza o Dropbox (um computador por vez)
    python sincronizar.py --clonar --aplicar       # também clona o que só existe no GitHub
"""
import argparse
import os
import sys

from techsync import nucleo, relatorio, terminal


def main(argv=None):
    terminal.preparar_saida()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--onde", choices=["local", "dropbox"], default="local")
    ap.add_argument("--clonar", action="store_true", help="clona na pasta local o que falta")
    ap.add_argument("--aplicar", action="store_true", help="sem isto, nada é alterado")
    a = ap.parse_args(argv)
    cfg = terminal.ler_config()
    raiz = relatorio.pastas(cfg)[a.onde]
    if not os.path.isdir(raiz):
        raise SystemExit(f"Pasta não configurada ou inexistente ({a.onde}).")
    estados = relatorio.coletar(raiz, cfg)
    print(f"{a.onde}: {raiz}")
    if not a.aplicar:
        print("SIMULAÇÃO: nada será alterado (use --aplicar).")
    falhas = 0
    for e in estados:
        nome = os.path.relpath(e.caminho, raiz)
        motivo = nucleo.motivo_para_nao_atualizar(e)
        if motivo == "em dia":
            continue
        if motivo:
            if e.atras or e.conflitos or e.travas:
                print(f"  pulado    {nome}: {motivo}")
        elif not a.aplicar:
            print(f"  avançaria {nome}: {e.atras} commit(s)")
        else:
            ok, saida = nucleo.atualizar(e)
            falhas += not ok
            print(f"  {'avançado ' if ok else 'FALHOU   '} {nome}: {e.atras} commit(s) {'' if ok else saida}")
    if a.clonar:
        local = estados if a.onde == "local" else relatorio.coletar(cfg["pasta_projetos"], cfg, buscar=False)
        for g in relatorio.sem_clone(relatorio.repos_do_github(), local, cfg):
            destino = os.path.join(cfg["pasta_projetos"], cfg["destino_clones"], g["name"])
            if os.path.exists(destino):
                print(f"  pulado    {g['name']}: a pasta {destino} já existe")
            elif not a.aplicar:
                print(f"  clonaria  {g['name']} em {destino}")
            else:
                codigo, saida = nucleo.git(cfg["pasta_projetos"], "clone", "--quiet", g["sshUrl"], destino, tempo=900)
                falhas += codigo != 0
                print(f"  {'clonado  ' if not codigo else 'FALHOU   '} {g['name']} {saida if codigo else ''}")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
