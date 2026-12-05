# -*- coding: utf-8 -*-
"""Leitura do estado dos repositórios e o único tipo de escrita: avanço rápido."""
import os
import subprocess
from dataclasses import dataclass, field

# no Windows, sem isto cada chamada ao Git pisca uma janela preta quando o programa não tem console
SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_confiar = False


def confiar_em_outros_donos(sim):
    """Liga o safe.directory=*: necessário em discos copiados de outro computador."""
    global _confiar
    _confiar = bool(sim)


def git(pasta, *args, tempo=180):
    """Devolve (código, saída). Nunca pede senha nem trava esperando teclado."""
    ambiente = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    ambiente.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    comando = ["git", "--no-optional-locks", "-c", "core.quotepath=false", "-c", "core.fsmonitor=false"]
    if _confiar:
        comando += ["-c", "safe.directory=*"]
    comando += ["-C", pasta, *args]
    try:
        p = subprocess.run(comando, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=tempo, env=ambiente, stdin=subprocess.DEVNULL, creationflags=SEM_JANELA)
    except FileNotFoundError:
        return 127, "o Git não está instalado (ou não está no PATH)"
    except subprocess.TimeoutExpired:
        return 124, "tempo esgotado"
    return p.returncode, (p.stdout if p.returncode == 0 else p.stderr).rstrip("\n")


@dataclass
class Estado:
    caminho: str
    remoto: str = ""
    ramo: str = ""
    acompanha: str = ""
    atras: int = 0
    a_frente: int = 0
    fora_do_remoto: int = 0
    modificados: list = field(default_factory=list)
    novos: list = field(default_factory=list)
    ultimo: str = ""
    travas: list = field(default_factory=list)
    conflitos: list = field(default_factory=list)
    erro: str = ""
    erro_rede: str = ""


def nome_do_remoto(url):
    nome = url.rstrip("/").replace(":", "/").split("/")[-1].lower()
    return nome[:-4] if nome.endswith(".git") else nome


def _marcas_no_git(pasta):
    """Travas do Git e cópias em conflito que o Dropbox deixa dentro do .git."""
    codigo, dir_git = git(pasta, "rev-parse", "--absolute-git-dir")
    travas, conflitos = [], []
    if codigo:
        return travas, conflitos
    for base, pastas, arquivos in os.walk(dir_git):
        pastas[:] = [p for p in pastas if p in ("refs", "heads", "remotes", "origin", "tags")]
        for nome in arquivos:
            if nome.endswith(".lock"):
                travas.append(nome)
            if "conflicted copy" in nome.lower() or "em conflito" in nome.lower():
                conflitos.append(nome)
    return travas, conflitos


def inspecionar(pasta, buscar=True):
    e = Estado(caminho=pasta)
    codigo, url = git(pasta, "remote", "get-url", "origin")
    e.remoto = "" if codigo else url
    if e.remoto and buscar:
        codigo, saida = git(pasta, "fetch", "--prune", "--quiet", "origin")
        if codigo:
            e.erro_rede = saida[:200]
    codigo, saida = git(pasta, "status", "--porcelain", "-z", "--untracked-files=all")
    if codigo:
        e.erro = saida[:200]
        return e
    itens = iter(saida.split("\0"))
    for item in itens:
        if not item:
            continue
        marca, nome = item[:2], item[3:]
        if marca == "??":
            e.novos.append(nome)
        else:
            e.modificados.append(nome)
            if "R" in marca or "C" in marca:
                next(itens, None)  # nome antigo
    e.ramo = git(pasta, "branch", "--show-current")[1]
    codigo, saida = git(pasta, "rev-parse", "--abbrev-ref", "@{u}")
    e.acompanha = "" if codigo else saida
    if e.acompanha:
        codigo, saida = git(pasta, "rev-list", "--left-right", "--count", "HEAD...@{u}")
        if not codigo:
            e.a_frente, e.atras = (int(n) for n in saida.split())
    if e.remoto:
        codigo, saida = git(pasta, "rev-list", "--count", "--branches", "--not", "--remotes")
        e.fora_do_remoto = 0 if codigo else int(saida)
    codigo, saida = git(pasta, "log", "-1", "--format=%cs %h %s")
    e.ultimo = "(sem commits)" if codigo else saida
    e.travas, e.conflitos = _marcas_no_git(pasta)
    e.novos.sort()
    return e


def motivo_para_nao_atualizar(e):
    """Texto vazio significa que o avanço rápido é permitido."""
    if e.erro:
        return "erro do Git: " + e.erro
    if not e.remoto:
        return "sem GitHub"
    if not e.acompanha:
        return "ramo atual não acompanha nenhum ramo remoto"
    if e.conflitos:
        return "há cópia em conflito do Dropbox dentro do .git"
    if e.travas:
        return "há trava do Git (outra operação em andamento?)"
    if e.erro_rede:
        return "não foi possível consultar o GitHub"
    if not e.atras:
        return "em dia"
    if e.a_frente:
        return "o histórico divergiu (há commits dos dois lados)"
    if e.modificados:
        return "há alterações sem commit"
    return ""


def atualizar(e):
    motivo = motivo_para_nao_atualizar(e)
    if motivo:
        return False, motivo
    codigo, saida = git(e.caminho, "merge", "--ff-only", "--quiet", "@{u}")
    return codigo == 0, saida[:300]


def _sem_crlf(caminho):
    with open(caminho, "rb") as f:
        return f.read().replace(b"\r\n", b"\n")


def _conteudo_conhecido(repo, outro, nome):
    """O arquivo `nome` de `outro` já existe em `repo`, no disco ou em algum commit?"""
    origem, aqui = os.path.join(outro, nome), os.path.join(repo, nome)
    if not os.path.isfile(origem):
        return True
    if os.path.isfile(aqui) and _sem_crlf(origem) == _sem_crlf(aqui):
        return True
    codigo, blob = git(repo, "hash-object", f"--path={nome}", origem)
    if codigo:
        return False
    codigo, saida = git(repo, "log", "--all", "-1", "--format=%h", f"--find-object={blob}")
    return codigo == 0 and bool(saida)


def comparar(local, dropbox):
    """(quem tem os commits mais novos, arquivos sem commit que só existem no Dropbox)."""
    a, b = git(local, "rev-parse", "HEAD")[1], git(dropbox, "rev-parse", "HEAD")[1]
    situacao = ""
    if a != b:
        if git(local, "merge-base", "--is-ancestor", b, a)[0] == 0:
            situacao = "local mais novo"
        elif git(dropbox, "merge-base", "--is-ancestor", a, b)[0] == 0:
            situacao = "Dropbox mais novo"
        else:
            situacao = "divergiram"
    e = inspecionar(dropbox, buscar=False)
    so_la = [n for n in sorted(e.modificados + e.novos) if not _conteudo_conhecido(local, dropbox, n)]
    return situacao, so_la


def achar_repos(raiz, ignorar):
    achados = []
    for base, pastas, arquivos in os.walk(raiz):
        if ".git" in pastas or ".git" in arquivos:
            achados.append(base)
        pastas[:] = sorted(p for p in pastas if p != ".git" and p not in ignorar)
    return achados


def pastas_sem_git(raiz, agrupadoras, ignorar):
    """Pastas de 1º nível (e de 1º nível dentro das agrupadoras) sem Git em lugar nenhum."""
    soltas = []
    for grupo in [""] + list(agrupadoras):
        onde = os.path.join(raiz, grupo)
        if not os.path.isdir(onde):
            continue
        for item in os.scandir(onde):
            if not item.is_dir() or item.name in ignorar or item.name in agrupadoras:
                continue
            if not achar_repos(item.path, ignorar):
                soltas.append(f"{grupo}/{item.name}" if grupo else item.name)
    return sorted(soltas)


EXECUTAVEIS = (".exe", ".msi", ".msix", ".appx", ".apk", ".aab", ".ipa", ".dmg", ".pkg", ".deb", ".rpm",
               ".appimage", ".snap", ".flatpak", ".scr")
EXTENSOES_DE_SEGREDO = (".pem", ".key", ".pfx", ".p12", ".kdbx", ".jks", ".keystore", ".ppk")
NOMES_DE_SEGREDO = ("id_rsa", "id_ed25519", "id_ecdsa", ".env", ".netrc")


def _parece_segredo(caminho):
    nome = caminho.rsplit("/", 1)[-1].lower()
    if nome.endswith((".example", ".exemplo", ".sample", ".pub")):
        return False
    return (nome in NOMES_DE_SEGREDO or nome.startswith(".env.") or nome.endswith(EXTENSOES_DE_SEGREDO)
            or "recovery-codes" in nome or (nome.startswith(("credentials", "client_secret")) and nome.endswith(".json")))


@dataclass
class Previa:
    """O que iria para o GitHub em um envio."""
    cabeca: str = ""
    commits: list = field(default_factory=list)  # (hash curto, assunto)
    arquivos: list = field(default_factory=list)
    executaveis: list = field(default_factory=list)
    suspeitos: list = field(default_factory=list)
    erro: str = ""


def previa_de_envio(e):
    p = Previa()
    codigo, p.cabeca = git(e.caminho, "rev-parse", "HEAD")
    codigo_log, log = git(e.caminho, "log", "--format=%h%x09%s", "@{u}..HEAD")
    # cada commit, e não só a diferença final: o que foi apagado depois também vai para o histórico
    codigo_arq, por_commit = git(e.caminho, "log", "--format=", "--name-only", "--no-renames",
                                 "--diff-filter=AMT", "@{u}..HEAD")
    codigo_dif, finais = git(e.caminho, "diff", "--name-only", "--no-renames", "--diff-filter=AMT", "@{u}", "HEAD")
    if codigo or codigo_log or codigo_arq or codigo_dif:
        p.erro = "não foi possível listar o que seria enviado"
        return p
    p.commits = [tuple(linha.split("\t", 1)) for linha in log.splitlines()]
    p.arquivos = sorted({n for n in (por_commit + "\n" + finais).splitlines() if n})
    p.executaveis = [n for n in p.arquivos if n.lower().endswith(EXECUTAVEIS)]
    p.suspeitos = [n for n in p.arquivos if _parece_segredo(n)]
    return p


def motivo_para_nao_enviar(e):
    """Texto vazio significa que o envio é permitido."""
    if e.erro:
        return "erro do Git: " + e.erro
    if not e.remoto:
        return "sem GitHub"
    if not e.acompanha.startswith("origin/"):
        return "ramo atual não acompanha nenhum ramo do GitHub"
    if e.conflitos:
        return "há cópia em conflito do Dropbox dentro do .git"
    if e.travas:
        return "há trava do Git (outra operação em andamento?)"
    if e.erro_rede:
        return "não foi possível consultar o GitHub"
    if not e.a_frente:
        return "nada para enviar"
    if e.atras:
        return "o histórico divergiu (há commits dos dois lados)"
    return ""


def enviar(e, confirmado="", bloquear_executaveis=True):
    """Push de commits já feitos. Nunca força. `confirmado` é o commit que a pessoa viu antes de aceitar."""
    agora = inspecionar(e.caminho, buscar=True)
    motivo = motivo_para_nao_enviar(agora)
    if motivo:
        return False, motivo
    previa = previa_de_envio(agora)
    if previa.erro:
        return False, previa.erro
    if confirmado and previa.cabeca != confirmado:
        return False, "o projeto mudou depois da confirmação; confira de novo"
    if bloquear_executaveis and previa.executaveis:
        return False, "há executáveis ou instaladores nos commits: " + ", ".join(previa.executaveis[:5])
    ramo = agora.acompanha.split("/", 1)[1]
    codigo, saida = git(agora.caminho, "push", "--quiet", "--no-follow-tags", "origin",
                        f"{previa.cabeca}:refs/heads/{ramo}", tempo=900)
    return codigo == 0, "" if codigo == 0 else saida[:400]
