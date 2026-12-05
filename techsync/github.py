# -*- coding: utf-8 -*-
"""Repositórios de uma conta do GitHub.

Com o GitHub CLI (`gh auth login`) aparecem também os privados da própria conta. Sem ele, a API
pública mostra só os públicos. O programa não pede, não lê e não guarda senha nem token.
"""
import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from . import nucleo
from .config import USUARIO_VALIDO

NOME_VALIDO = re.compile(r"[A-Za-z0-9_.][A-Za-z0-9_.-]{0,99}")
RESERVADOS = re.compile(r"(?i)(con|prn|aux|nul|com[0-9]|lpt[0-9])(\..*)?")
ENDERECO = re.compile(r"(?i)(?:https?://(?:[^/@]+@)?github\.com/|ssh://git@github\.com/|git@github\.com:)"
                      r"([A-Za-z0-9-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?")
PAGINAS_NO_MAXIMO = 20


class ErroGitHub(Exception):
    pass


def nome_valido(nome):
    """O nome vira uma pasta no computador: nada de caminho, nome reservado ou `.git`."""
    return bool(NOME_VALIDO.fullmatch(nome)) and not nome.endswith(".") and nome.lower() != ".git" \
        and not RESERVADOS.fullmatch(nome)


@dataclass
class Repo:
    dono: str
    nome: str
    privado: bool = False
    arquivado: bool = False
    atualizado: str = ""

    @property
    def completo(self):
        return f"{self.dono}/{self.nome}"

    @property
    def url_web(self):
        return f"https://github.com/{self.completo}"

    def url_clone(self, protocolo):
        if protocolo == "ssh":
            return f"git@github.com:{self.completo}.git"
        return self.url_web + ".git"


@dataclass
class Consulta:
    usuario: str
    modo: str  # "login" (inclui privados) ou "publico"
    repos: list = field(default_factory=list)
    aviso: str = ""


def chave(url):
    """'dono/nome' em minúsculas, ou vazio se o endereço não for do GitHub."""
    achado = ENDERECO.fullmatch(url.strip())
    return f"{achado[1]}/{achado[2]}".lower() if achado else ""


def nao_clonados(repos, estados):
    tem = {chave(e.remoto) for e in estados}
    return [r for r in repos if r.completo.lower() not in tem]


def _gh(rodar, *args):
    """Saída do gh, ou None se ele não existir, não estiver logado ou falhar."""
    try:
        p = rodar(["gh", *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                  timeout=120, stdin=subprocess.DEVNULL, creationflags=nucleo.SEM_JANELA)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout if p.returncode == 0 else None


def conta_logada(rodar=subprocess.run):
    saida = _gh(rodar, "api", "user", "--jq", ".login")
    return saida.strip() if saida and USUARIO_VALIDO.fullmatch(saida.strip()) else ""


def _pelo_gh(rodar, usuario):
    saida = _gh(rodar, "repo", "list", usuario, "--limit", "1000",
                "--json", "name,owner,isPrivate,isArchived,pushedAt")
    if saida is None:
        return None
    try:
        return [(i["owner"]["login"], i["name"], i["isPrivate"], i["isArchived"], i.get("pushedAt") or "")
                for i in json.loads(saida)]
    except (ValueError, KeyError, TypeError):
        return None


def _pela_api(abrir, usuario):
    itens = []
    for pagina in range(1, PAGINAS_NO_MAXIMO + 1):
        pedido = urllib.request.Request(
            f"https://api.github.com/users/{usuario}/repos?per_page=100&page={pagina}",
            headers={"Accept": "application/vnd.github+json", "User-Agent": "TechSync"})
        try:
            with abrir(pedido, timeout=60) as resposta:
                lote = json.load(resposta)
            itens += [(i["owner"]["login"], i["name"], i["private"], i["archived"], i.get("pushed_at") or "")
                      for i in lote]
        except urllib.error.HTTPError as erro:
            if erro.code == 404:
                raise ErroGitHub(f"usuário {usuario} não encontrado no GitHub") from erro
            if erro.code in (403, 429):
                raise ErroGitHub("o GitHub atingiu o limite de consultas sem login; "
                                 "entre com `gh auth login` ou tente mais tarde") from erro
            raise ErroGitHub(f"o GitHub respondeu com erro {erro.code}") from erro
        except (OSError, ValueError, KeyError, TypeError) as erro:
            raise ErroGitHub("não foi possível consultar o GitHub (verifique a rede)") from erro
        if len(lote) < 100:
            break
    return itens


def listar(cfg, rodar=subprocess.run, abrir=urllib.request.urlopen):
    logado = conta_logada(rodar)
    usuario = cfg["github"]["usuario"] or logado
    if not usuario:
        raise ErroGitHub("informe o usuário do GitHub nas configurações ou entre com `gh auth login`")
    itens = _pelo_gh(rodar, usuario) if logado else None
    modo = "login" if itens is not None and logado.lower() == usuario.lower() else "publico"
    if itens is None:
        itens = _pela_api(abrir, usuario)
    ignorados = {n.lower() for n in cfg["ignorar_repositorios"]}
    consulta, recusados = Consulta(usuario, modo), 0
    for dono, nome, privado, arquivado, atualizado in itens:
        if not (USUARIO_VALIDO.fullmatch(str(dono)) and nome_valido(str(nome))):
            recusados += 1
        elif nome.lower() not in ignorados and (cfg["github"]["incluir_arquivados"] or not arquivado):
            consulta.repos.append(Repo(dono, nome, bool(privado), bool(arquivado), atualizado[:10]))
    consulta.repos.sort(key=lambda r: r.nome.lower())
    if recusados:
        consulta.aviso = f"{recusados} repositório(s) com nome que não pode virar pasta foram deixados de fora"
    return consulta


def destino_do_clone(cfg, repo):
    return os.path.abspath(os.path.join(cfg["pasta_projetos"], cfg["destino_clones"], repo.nome))


def clonar(cfg, repo):
    """(deu certo, mensagem). Só cria pasta nova; não roda nada do que foi baixado."""
    if not nome_valido(repo.nome):
        return False, f"nome de repositório recusado: {repo.nome!r}"
    destino = destino_do_clone(cfg, repo)
    if os.path.lexists(destino):
        return False, f"a pasta {destino} já existe"
    codigo, saida = nucleo.git(cfg["pasta_projetos"], "clone", "--quiet", "--",
                               repo.url_clone(cfg["github"]["protocolo"]), destino, tempo=1800)
    return codigo == 0, destino if codigo == 0 else saida[:400]
