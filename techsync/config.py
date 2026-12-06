# -*- coding: utf-8 -*-
"""Configuração de cada pessoa, em um .json fora da pasta do programa."""
import copy
import json
import os
import re
import sys
import tempfile

VERSAO = 1
PROTOCOLOS = ("https", "ssh")
TEMAS = ("sistema", "claro", "escuro")
USUARIO_VALIDO = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")

_PADRAO = {
    "versao": VERSAO,
    "github": {"usuario": "", "protocolo": "https", "incluir_arquivados": False},
    "pasta_projetos": "",
    "pasta_dropbox": "",
    "pasta_pendentes": "",
    "destino_clones": "",
    "pastas_agrupadoras": [],
    "ignorar_pastas": ["_Backups_Zip", ".venv", "venv", "node_modules", "__pycache__", "build",
                       "dist", ".gradle", "target", ".claude", ".idea", ".vscode", ".pytest_cache"],
    "ignorar_repositorios": [],
    "bloquear_envio_de_executaveis": True,
    "confiar_em_pastas_de_outro_usuario": False,
    "tema": "sistema",
}


class ErroConfig(ValueError):
    pass


def padrao():
    return copy.deepcopy(_PADRAO)


def caminho_padrao(env=None, sistema=None):
    env = os.environ if env is None else env
    sistema = sistema or sys.platform
    if env.get("TECHSYNC_CONFIG"):
        return env["TECHSYNC_CONFIG"]
    if sistema == "win32":
        base = env.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "TechSync", "config.json")
    base = env.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "techsync", "config.json")


def _sai_da_pasta(caminho):
    partes = caminho.replace("\\", "/").split("/")
    return caminho.startswith(("/", "\\")) or ":" in caminho or ".." in partes


def relativo_a(destino, pasta):
    """Aceita o caminho completo de uma pasta dentro de `pasta` e o devolve como subpasta ('' = a própria pasta)."""
    if not destino or not pasta or not _sai_da_pasta(destino):
        return destino
    try:
        base, alvo = os.path.abspath(pasta), os.path.abspath(destino)
        if os.path.commonpath([os.path.normcase(base), os.path.normcase(alvo)]) != os.path.normcase(base):
            return destino
        rel = os.path.relpath(alvo, base)
    except ValueError:  # outro disco
        return destino
    return "" if rel == "." else rel.replace("\\", "/")


def _mesmo_tipo(valor, modelo):
    if isinstance(modelo, list):
        return isinstance(valor, list) and all(isinstance(v, str) for v in valor)
    return type(valor) is type(modelo)


def normalizar(dados):
    """Completa com os valores padrão e recusa o que estiver errado."""
    if not isinstance(dados, dict):
        raise ErroConfig("o arquivo de configuração precisa conter um objeto JSON")
    cfg, erros = padrao(), []
    for chave, modelo in _PADRAO.items():
        if chave not in dados:
            continue
        valor = dados[chave]
        if chave == "github" and isinstance(valor, dict):
            for sub, sub_modelo in modelo.items():
                if sub in valor:
                    if _mesmo_tipo(valor[sub], sub_modelo):
                        cfg["github"][sub] = valor[sub]
                    else:
                        erros.append(f"github.{sub} tem tipo errado")
        elif _mesmo_tipo(valor, modelo):
            cfg[chave] = copy.deepcopy(valor)
        else:
            erros.append(f"{chave} tem tipo errado")
    github = cfg["github"]
    if cfg["versao"] > VERSAO:
        erros.append("a versão do arquivo é mais nova que este programa")
    if github["usuario"] and not USUARIO_VALIDO.fullmatch(github["usuario"]):
        erros.append("nome de usuário do GitHub inválido")
    if github["protocolo"] not in PROTOCOLOS:
        erros.append("protocolo deve ser https ou ssh")
    if cfg["tema"] not in TEMAS:
        erros.append("tema deve ser sistema, claro ou escuro")
    cfg["destino_clones"] = relativo_a(cfg["destino_clones"], cfg["pasta_projetos"])
    if _sai_da_pasta(cfg["destino_clones"]):
        erros.append(f"destino_clones (subpasta para novos clones: {cfg['destino_clones']}) precisa ficar dentro da pasta dos "
                     "projetos: escolha uma pasta dentro dela, escreva só o nome (ex.: TECHTERRA) ou deixe em branco")
    if erros:
        raise ErroConfig("; ".join(erros))
    return cfg


def carregar(caminho=None):
    """None se ainda não há configuração (primeira abertura)."""
    caminho = caminho or caminho_padrao()
    try:
        with open(caminho, encoding="utf-8-sig") as f:
            dados = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as erro:
        raise ErroConfig(f"não foi possível ler {caminho}: {erro}") from erro
    return normalizar(dados)


def salvar(cfg, caminho=None):
    """Valida e grava de uma vez: uma falha no meio não estraga o arquivo anterior."""
    caminho = caminho or caminho_padrao()
    cfg = normalizar(cfg)
    pasta = os.path.dirname(os.path.abspath(caminho))
    os.makedirs(pasta, exist_ok=True)
    descritor, temporario = tempfile.mkstemp(dir=pasta, suffix=".tmp")
    try:
        with os.fdopen(descritor, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(temporario, caminho)
    finally:
        if os.path.exists(temporario):
            os.remove(temporario)


def pendencias(cfg):
    """O que falta para o programa poder trabalhar."""
    pasta = cfg["pasta_projetos"]
    if not pasta:
        return ["escolha a pasta dos projetos"]
    if not os.path.isdir(pasta):
        return [f"a pasta dos projetos não existe: {pasta}"]
    return []
