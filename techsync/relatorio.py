# -*- coding: utf-8 -*-
"""Coleta o estado das pastas e do GitHub e monta o relatório em Markdown."""
import datetime as dt
import filecmp
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

from . import nucleo


def coletar(raiz, cfg, buscar=True):
    if not raiz or not os.path.isdir(raiz):
        return []
    repos = nucleo.achar_repos(raiz, set(cfg.get("ignorar_pastas", [])))
    with ThreadPoolExecutor(6) as ex:
        return list(ex.map(lambda p: nucleo.inspecionar(p, buscar=buscar), repos))


def repos_do_github():
    """Lista pelo gh; None se o gh não estiver instalado ou autenticado."""
    try:
        p = subprocess.run(["gh", "repo", "list", "--limit", "300", "--json", "name,sshUrl,pushedAt"],
                           capture_output=True, text=True, encoding="utf-8", timeout=120)
        return json.loads(p.stdout) if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def sem_clone(github, estados, cfg):
    tem = {nucleo.nome_do_remoto(e.remoto) for e in estados if e.remoto}
    fora = {n.lower() for n in cfg.get("ignorar_repositorios", [])}
    return [g for g in github or [] if g["name"].lower() not in tem | fora]


def nao_versionados_fora_do_dropbox(e, raiz_local, destinos):
    """Arquivos novos (não ignorados) sem cópia idêntica em nenhum dos destinos."""
    rel = os.path.relpath(e.caminho, raiz_local)
    faltam = []
    for nome in e.novos:
        origem = os.path.join(e.caminho, nome)
        if not os.path.isfile(origem):
            continue
        copias = (os.path.join(d, rel, nome) for d in destinos if d)
        if not any(os.path.isfile(c) and filecmp.cmp(origem, c, shallow=False) for c in copias):
            faltam.append(nome)
    return faltam


def pastas(cfg):
    """As três pastas da configuração, com os nomes que o relatório usa."""
    return {"local": cfg["pasta_projetos"], "dropbox": cfg["pasta_dropbox"], "pendentes": cfg["pasta_pendentes"]}


def _curto(lista, n=5):
    texto = ", ".join(lista[:n])
    return texto + (f" (+{len(lista) - n})" if len(lista) > n else "")


def _secao_repos(titulo, raiz, estados):
    linhas = [f"## {titulo}: {raiz}", ""]
    if not estados:
        return linhas + ["Pasta não encontrada ou sem repositórios.", ""]
    em_dia = 0
    for e in sorted(estados, key=lambda x: x.caminho.lower()):
        notas = []
        if e.erro:
            notas.append("erro: " + e.erro)
        if e.erro_rede:
            notas.append("sem resposta do GitHub: " + e.erro_rede)
        if not e.remoto:
            notas.append("**sem GitHub**")
        if e.atras:
            notas.append(f"**{e.atras} commit(s) atrás**")
        if e.fora_do_remoto:
            notas.append(f"**{e.fora_do_remoto} commit(s) sem push**")
        if e.modificados:
            notas.append(f"sem commit: {_curto(e.modificados)}")
        if e.novos:
            notas.append(f"novos: {_curto(e.novos)}")
        if e.conflitos:
            notas.append(f"**CONFLITO do Dropbox no .git: {_curto(e.conflitos)}**")
        if e.travas:
            notas.append(f"trava do Git: {_curto(e.travas)}")
        if not notas:
            em_dia += 1
            continue
        linhas.append(f"- `{os.path.relpath(e.caminho, raiz)}` [{e.ramo}] — " + "; ".join(notas))
    return linhas + ["", f"Em dia e sem pendências: {em_dia} de {len(estados)}.", ""]


def secao_mais_novo(dirs, local, dropbox):
    linhas = ["## Onde está o mais novo (mesmo projeto nos dois lados)", ""]
    do_dropbox = {os.path.relpath(e.caminho, dirs.get("dropbox", "")).lower(): e for e in dropbox}
    achou = False
    for e in sorted(local, key=lambda x: x.caminho.lower()):
        rel = os.path.relpath(e.caminho, dirs["local"])
        outro = do_dropbox.get(rel.lower())
        if not outro:
            continue
        situacao, so_la = nucleo.comparar(e.caminho, outro.caminho)
        notas = [situacao] if situacao else []
        if so_la:
            notas.append(f"**só no Dropbox (sem commit):** {_curto(so_la)}")
        if notas:
            achou = True
            linhas.append(f"- `{rel}`: " + "; ".join(notas))
    so_dbx = sorted(set(do_dropbox) - {os.path.relpath(e.caminho, dirs["local"]).lower() for e in local})
    for rel in so_dbx:
        achou = True
        linhas.append(f"- `{rel}`: repositório só no Dropbox")
    if not achou:
        linhas.append("Nada de diferente.")
    return linhas + [""]


def montar(dirs, cfg, local, dropbox, github):
    ignorar = set(cfg.get("ignorar_pastas", []))
    agrupadoras = cfg.get("pastas_agrupadoras", [])
    agora = dt.datetime.now().strftime("%d/%m/%Y %H:%M")
    linhas = [f"# Verificação de projetos — {agora}", ""]
    linhas += _secao_repos("Local", dirs["local"], local)
    linhas += _secao_repos("Dropbox", dirs.get("dropbox", ""), dropbox)
    if dropbox:
        linhas += secao_mais_novo(dirs, local, dropbox)

    linhas += ["## GitHub sem clone na pasta local", ""]
    if github is None:
        linhas.append("Não consultado (gh ausente, sem login ou sem rede).")
    else:
        faltam = sem_clone(github, local, cfg)
        linhas += [f"- {g['name']} (último envio {g['pushedAt'][:10]})" for g in faltam] or ["Nenhum."]

    linhas += ["", "## Arquivos novos locais sem cópia no Dropbox", ""]
    destinos = [dirs.get("dropbox", ""), dirs.get("pendentes", "")]
    achou = False
    for e in local:
        faltam = nao_versionados_fora_do_dropbox(e, dirs["local"], destinos)
        if faltam:
            achou = True
            linhas.append(f"- `{os.path.relpath(e.caminho, dirs['local'])}`: {_curto(faltam, 8)}")
    if not achou:
        linhas.append("Nenhum.")

    linhas += ["", "## Pastas sem Git (o GitHub não leva)", ""]
    for rotulo, raiz in (("local", dirs["local"]), ("Dropbox", dirs.get("dropbox", ""))):
        if raiz and os.path.isdir(raiz):
            soltas = nucleo.pastas_sem_git(raiz, agrupadoras, ignorar)
            linhas.append(f"- {rotulo}: {', '.join(soltas) or 'nenhuma'}")
    return "\n".join(linhas) + "\n"
