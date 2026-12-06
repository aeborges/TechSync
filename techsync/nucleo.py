# -*- coding: utf-8 -*-
"""Leitura do estado dos repositórios e as escritas permitidas: avanço rápido, commit escolhido e push."""
import hashlib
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


def git(pasta, *args, tempo=180, entrada=None):
    """Devolve (código, saída). Nunca pede senha nem trava esperando teclado."""
    ambiente = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    ambiente.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    comando = ["git", "--no-optional-locks", "-c", "core.quotepath=false", "-c", "core.fsmonitor=false"]
    if _confiar:
        comando += ["-c", "safe.directory=*"]
    comando += ["-C", pasta, *args]
    try:
        p = subprocess.run(comando, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=tempo, env=ambiente, creationflags=SEM_JANELA,
                           **({"stdin": subprocess.DEVNULL} if entrada is None else {"input": entrada}))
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


# ---- commit ------------------------------------------------------------------
# Só entra o que a pessoa escolheu: nunca `add -A`, e o que já estava preparado e não foi escolhido continua lá.
TIPOS_DE_CONFLITO = ("DD", "AU", "UD", "UA", "DU", "AA", "UU")
OPERACOES = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")
LIMITE_DA_DIFERENCA = 200_000


@dataclass
class Alteracao:
    caminho: str
    tipo: str  # modificado, novo, apagado, renomeado ou conflito
    antigo: str = ""
    impressao: str = ""  # conteúdo na hora em que a pessoa viu a lista
    bloqueio: str = ""

    @property
    def executavel(self):
        return self.tipo != "apagado" and self.caminho.lower().endswith(EXECUTAVEIS)

    @property
    def suspeito(self):
        return self.tipo != "apagado" and _parece_segredo(self.caminho)

    @property
    def marcado(self):
        """Marcação inicial: arquivo novo, executável ou com cara de segredo só entra se a pessoa pedir."""
        return not (self.bloqueio or self.tipo in ("novo", "conflito") or self.executavel or self.suspeito)


def _impressao(caminho):
    if os.path.islink(caminho):
        return "atalho:" + os.readlink(caminho)
    if not os.path.isfile(caminho):
        return ""
    soma = hashlib.sha256()
    try:
        with open(caminho, "rb") as f:
            for parte in iter(lambda: f.read(1 << 20), b""):
                soma.update(parte)
    except OSError:
        return "ilegível"
    return soma.hexdigest()


def alteracoes(pasta):
    codigo, saida = git(pasta, "status", "--porcelain", "-z", "--untracked-files=all")
    if codigo:
        return []
    lista, itens = [], iter(saida.split("\0"))
    for item in itens:
        if not item:
            continue
        marca, nome, antigo = item[:2], item[3:], ""
        if "R" in marca or "C" in marca:
            antigo = next(itens, "")
        if marca in TIPOS_DE_CONFLITO:
            tipo = "conflito"
        elif marca == "??" or marca[0] == "A" or "C" in marca:
            tipo, antigo = "novo", ""
        elif "R" in marca:
            tipo = "renomeado"
        elif "D" in marca:
            tipo = "apagado"
        else:
            tipo = "modificado"
        a = Alteracao(nome, tipo, antigo, _impressao(os.path.join(pasta, nome)))
        if nome.endswith("/"):
            a.bloqueio = "é outro repositório dentro deste"
        lista.append(a)
    return sorted(lista, key=lambda a: (a.tipo == "novo", a.caminho.lower()))


def diferenca(pasta, a):
    """O que mudou no arquivo, em texto."""
    if a.bloqueio:
        return a.bloqueio
    caminho = os.path.join(pasta, a.caminho)
    if a.tipo != "novo":
        nomes = [n for n in (a.antigo, a.caminho) if n]
        codigo, saida = git(pasta, "--literal-pathspecs", "diff", "--no-ext-diff", "--no-textconv", "-M",
                            "HEAD", "--", *nomes)
        if not codigo:
            return saida[:LIMITE_DA_DIFERENCA] or "(sem diferença de conteúdo)"
    if os.path.islink(caminho):
        return "atalho para " + os.readlink(caminho)
    try:
        with open(caminho, "rb") as f:
            dados = f.read(LIMITE_DA_DIFERENCA + 1)
    except OSError as erro:
        return f"não foi possível ler: {erro}"
    if b"\0" in dados:
        return f"arquivo binário ({os.path.getsize(caminho):,} bytes)".replace(",", ".")
    linhas = dados[:LIMITE_DA_DIFERENCA].decode("utf-8", errors="replace").splitlines()
    if len(dados) > LIMITE_DA_DIFERENCA:
        linhas.append("… (arquivo grande: mostrado só o começo)")
    return "\n".join(["arquivo novo"] + ["+" + linha for linha in linhas])


def autor(pasta):
    """(nome, e-mail) que ficarão gravados no commit, conforme a configuração do Git."""
    return tuple("" if codigo else valor.strip()
                 for codigo, valor in (git(pasta, "config", "user." + campo) for campo in ("name", "email")))


def motivo_para_nao_commitar(e):
    """Texto vazio significa que o commit é permitido."""
    if e.erro:
        return "erro do Git: " + e.erro
    if e.conflitos:
        return "há cópia em conflito do Dropbox dentro do .git"
    if e.travas:
        return "há trava do Git (outra operação em andamento?)"
    codigo, dir_git = git(e.caminho, "rev-parse", "--absolute-git-dir")
    if codigo:
        return "erro do Git: " + dir_git[:200]
    if any(os.path.exists(os.path.join(dir_git, nome)) for nome in OPERACOES):
        return "há merge, rebase ou cherry-pick em andamento: termine na sua ferramenta de desenvolvimento"
    if not e.ramo:
        return "o projeto não está em um ramo (HEAD solto)"
    if not (e.modificados or e.novos):
        return "não há alterações para commitar"
    if any(a.tipo == "conflito" for a in alteracoes(e.caminho)):
        return "há conflitos não resolvidos"
    return ""


def commitar(pasta, escolhidos, mensagem, bloquear_executaveis=True):
    """Commit somente dos `escolhidos` (como vieram de `alteracoes`). Devolve (ok, hash ou motivo)."""
    motivo = motivo_para_nao_commitar(inspecionar(pasta, buscar=False))
    if motivo:
        return False, motivo
    if not escolhidos:
        return False, "nenhum arquivo foi escolhido"
    if not mensagem.strip():
        return False, "escreva a mensagem do commit"
    if not all(autor(pasta)):
        return False, ("o Git não sabe quem é você: configure com `git config --global user.name \"Seu Nome\"` "
                       "e `git config --global user.email voce@exemplo.com`")
    agora = {a.caminho: a for a in alteracoes(pasta)}
    mudaram = [a.caminho for a in escolhidos
               if a.caminho not in agora or (agora[a.caminho].tipo, agora[a.caminho].impressao) != (a.tipo, a.impressao)]
    if mudaram:
        return False, "mudou depois que a lista foi aberta; confira de novo: " + ", ".join(mudaram[:5])
    bloqueados = [a.caminho for a in escolhidos if a.bloqueio]
    if bloqueados:
        return False, "não pode entrar no commit: " + ", ".join(bloqueados[:5])
    executaveis = [a.caminho for a in escolhidos if a.executavel]
    if bloquear_executaveis and executaveis:
        return False, "há executáveis ou instaladores escolhidos: " + ", ".join(executaveis[:5])

    # a lista de arquivos vai pela entrada padrão: não há limite de tamanho nem nome interpretado como padrão
    def com_lista(nomes, *args):
        return git(pasta, "--literal-pathspecs", *args, "--pathspec-from-file=-", "--pathspec-file-nul",
                   entrada="\0".join(nomes), tempo=900)

    nao_versionados = set(git(pasta, "ls-files", "-z", "--others", "--exclude-standard")[1].split("\0"))
    acrescentar = [a.caminho for a in escolhidos if a.caminho in nao_versionados]
    if acrescentar:
        codigo, saida = com_lista(acrescentar, "add")
        if codigo:
            return False, saida[:400]
    nomes = [n for a in escolhidos for n in (a.antigo, a.caminho) if n]
    codigo, saida = com_lista(nomes, "commit", "--quiet", "--only", "-m", mensagem.strip())
    if codigo:
        if acrescentar:
            com_lista(acrescentar, "reset", "--quiet")  # devolve ao estado de antes, sem tocar nos arquivos
        return False, saida[:600] or "o Git recusou o commit"
    return True, git(pasta, "log", "-1", "--format=%h")[1]
