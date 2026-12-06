# -*- coding: utf-8 -*-
"""Atualiza as cópias atrasadas (avanço rápido) e, se pedido, envia commits já feitos. Nunca faz commit nem força.

    python sincronizar.py                          # só mostra o que faria (pasta local)
    python sincronizar.py --aplicar                # atualiza a pasta local
    python sincronizar.py --onde dropbox --aplicar # atualiza o Dropbox (um computador por vez) - sim, eu utilizo o dropbox, mas não para trabalhar direto nele ;-)
    python sincronizar.py --clonar --aplicar       # também clona o que só existe no GitHub
    python sincronizar.py --enviar --aplicar       # envia os commits da pasta local
"""
import argparse
import os
import sys

from techsync import github, nucleo, relatorio, terminal


def enviar(cfg, estados, aplicar):
    falhas = 0
    for e in estados:
        nome = os.path.relpath(e.caminho, cfg["pasta_projetos"])
        motivo = nucleo.motivo_para_nao_enviar(e)
        if motivo:
            if e.a_frente:
                print(f"  não envia {nome}: {motivo}")
            continue
        previa = nucleo.previa_de_envio(e)
        if previa.suspeitos:
            print(f"  ATENÇÃO   {nome}: parecem segredos: {', '.join(previa.suspeitos)}")
        if not aplicar:
            print(f"  enviaria  {nome}: {len(previa.commits)} commit(s)")
        elif previa.suspeitos:
            falhas += 1
            print(f"  não envia {nome}: confira e envie pela janela do programa")
        else:
            ok, saida = nucleo.enviar(e, previa.cabeca, cfg["bloquear_envio_de_executaveis"])
            falhas += not ok
            print(f"  {'enviado  ' if ok else 'FALHOU   '} {nome}: {len(previa.commits)} commit(s) {saida}")
    return falhas


def clonar(cfg, local, aplicar):
    try:
        consulta = github.listar(cfg)
    except github.ErroGitHub as erro:
        print("GitHub:", erro)
        return 1
    falhas = 0
    for repo in github.nao_clonados(consulta.repos, local):
        destino = github.destino_do_clone(cfg, repo)
        if os.path.lexists(destino):
            print(f"  pulado    {repo.nome}: a pasta {destino} já existe")
        elif not aplicar:
            print(f"  clonaria  {repo.completo} em {destino}")
        else:
            ok, saida = github.clonar(cfg, repo)
            falhas += not ok
            print(f"  {'clonado  ' if ok else 'FALHOU   '} {repo.completo} {'' if ok else saida}")
    return falhas


def main(argv=None):
    terminal.preparar_saida()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--onde", choices=["local", "dropbox"], default="local")
    ap.add_argument("--clonar", action="store_true", help="clona na pasta local o que falta")
    ap.add_argument("--enviar", action="store_true", help="push dos commits já feitos (só pasta local)")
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
    if a.enviar and a.onde == "local":
        falhas += enviar(cfg, estados, a.aplicar)
    if a.clonar:
        falhas += clonar(cfg, estados if a.onde == "local"
                         else relatorio.coletar(cfg["pasta_projetos"], cfg, buscar=False), a.aplicar)
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
