# -*- coding: utf-8 -*-
"""Junta pastas locais e repositórios do GitHub numa lista só e executa as ações sobre ela."""
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field

from . import github, nucleo, relatorio

# na ordem em que aparecem na lista
SITUACOES = {"problema": "Precisa de atenção", "atrasado": "Atrasado", "a_enviar": "A enviar",
             "nao_clonado": "Não clonado", "alteracoes": "Com alterações", "sem_github": "Sem GitHub",
             "em_dia": "Em dia"}


@dataclass
class Item:
    nome: str
    situacao: str
    detalhe: str
    estado: nucleo.Estado = None
    repo: github.Repo = None


@dataclass
class Resultado:
    itens: list = field(default_factory=list)
    consulta: github.Consulta = None
    aviso: str = ""

    def contagem(self):
        return {s: sum(i.situacao == s for i in self.itens) for s in SITUACOES}


@dataclass
class Feito:
    nome: str
    ok: bool
    mensagem: str = ""


def classificar(e):
    """(situação, explicação curta)."""
    if e.erro:
        return "problema", "erro do Git: " + e.erro
    if e.conflitos:
        return "problema", "cópia em conflito do Dropbox dentro do .git"
    if e.travas:
        return "problema", "trava do Git: " + ", ".join(e.travas[:3])
    if e.erro_rede:
        return "problema", "o GitHub não respondeu: " + e.erro_rede.splitlines()[0]
    if e.atras and e.a_frente:
        return "problema", f"o histórico divergiu: {e.a_frente} commit(s) aqui e {e.atras} no GitHub"
    notas = []
    if e.atras:
        notas.append(f"{e.atras} commit(s) para baixar")
    if e.a_frente:
        notas.append(f"{e.a_frente} commit(s) para enviar")
    elif e.fora_do_remoto:
        notas.append(f"{e.fora_do_remoto} commit(s) sem envio em outro ramo")
    if e.modificados:
        notas.append(f"{len(e.modificados)} sem commit")
        if e.atras:
            notas.append("não será atualizado enquanto houver alterações")
    if e.novos:
        notas.append(f"{len(e.novos)} novo(s)")
    if not e.remoto:
        situacao = "sem_github"
        notas.insert(0, "sem endereço remoto")
    elif e.atras:
        situacao = "atrasado"
    elif e.a_frente:
        situacao = "a_enviar"
    elif e.modificados or e.novos or e.fora_do_remoto:
        situacao = "alteracoes"
    else:
        situacao = "em_dia"
    return situacao, "; ".join(notas)


def _item(cfg, e):
    nome = os.path.relpath(e.caminho, cfg["pasta_projetos"])
    if nome == ".":
        nome = os.path.basename(os.path.normpath(e.caminho))
    return Item(nome.replace("\\", "/"), *classificar(e), estado=e)


def _ordem(item):
    return list(SITUACOES).index(item.situacao), item.nome.lower()


def verificar(cfg, buscar=True, progresso=None, listar=github.listar):
    nucleo.confiar_em_outros_donos(cfg["confiar_em_pastas_de_outro_usuario"])
    r = Resultado()
    pastas = nucleo.achar_repos(cfg["pasta_projetos"], set(cfg["ignorar_pastas"]))
    estados = []
    with ThreadPoolExecutor(6) as executor:
        tarefas = [executor.submit(nucleo.inspecionar, p, buscar) for p in pastas]
        for feito, tarefa in enumerate(as_completed(tarefas), 1):
            estados.append(tarefa.result())
            if progresso:
                progresso(feito, len(tarefas))
    r.itens = [_item(cfg, e) for e in estados]
    if buscar:
        try:
            r.consulta = listar(cfg)
            r.aviso = r.consulta.aviso
        except github.ErroGitHub as erro:
            r.aviso = str(erro)
    if r.consulta:
        for repo in github.nao_clonados(r.consulta.repos, estados):
            detalhe = ("privado; " if repo.privado else "") + f"último envio {repo.atualizado}"
            if os.path.lexists(github.destino_do_clone(cfg, repo)):
                detalhe = "já existe uma pasta com este nome sem ligação com o repositório"
            r.itens.append(Item(repo.nome, "nao_clonado", detalhe, repo=repo))
    r.itens.sort(key=_ordem)
    return r


def atualizar(itens, progresso=None):
    alvos = [i for i in itens if i.situacao == "atrasado"]
    feitos = []
    for n, item in enumerate(alvos, 1):
        agora = nucleo.inspecionar(item.estado.caminho)  # a pasta pode ter mudado desde a verificação
        feitos.append(Feito(item.nome, *nucleo.atualizar(agora)))
        if progresso:
            progresso(n, len(alvos))
    return feitos


@dataclass
class Rascunho:
    """O que a tela de commit precisa mostrar, ou o motivo para não abri-la."""
    estado: nucleo.Estado = None
    alteracoes: list = field(default_factory=list)
    autor: tuple = ("", "")
    motivo: str = ""


def tem_alteracoes(item):
    return bool(item.estado and (item.estado.modificados or item.estado.novos))


def preparar_commit(item):
    agora = nucleo.inspecionar(item.estado.caminho, buscar=False)
    agora.atras = item.estado.atras  # o que a última verificação viu no GitHub
    motivo = nucleo.motivo_para_nao_commitar(agora)
    if motivo:
        return Rascunho(agora, motivo=motivo)
    autor = nucleo.autor(agora.caminho)
    if not all(autor):
        return Rascunho(agora, motivo="o Git não sabe quem é você: configure com\n"
                        "git config --global user.name \"Seu Nome\"\n"
                        "git config --global user.email voce@exemplo.com")
    return Rascunho(agora, nucleo.alteracoes(agora.caminho), autor)


def commitar(cfg, item, escolhidos, mensagem):
    return Feito(item.nome, *nucleo.commitar(item.estado.caminho, escolhidos, mensagem,
                                             cfg["bloquear_envio_de_executaveis"]))


def previas(itens):
    """(item, prévia) de cada projeto que tem o que enviar."""
    return [(i, nucleo.previa_de_envio(i.estado)) for i in itens
            if i.estado and not nucleo.motivo_para_nao_enviar(i.estado)]


def enviar(cfg, confirmados, progresso=None):
    feitos = []
    for n, (item, previa) in enumerate(confirmados, 1):
        feitos.append(Feito(item.nome, *nucleo.enviar(item.estado, previa.cabeca,
                                                      cfg["bloquear_envio_de_executaveis"])))
        if progresso:
            progresso(n, len(confirmados))
    return feitos


def clonar(cfg, itens, progresso=None):
    alvos = [i for i in itens if i.situacao == "nao_clonado"]
    feitos = []
    for n, item in enumerate(alvos, 1):
        feitos.append(Feito(item.nome, *github.clonar(cfg, item.repo)))
        if progresso:
            progresso(n, len(alvos))
    return feitos


def relatorio_em_texto(cfg, resultado):
    local = [i.estado for i in resultado.itens if i.estado]
    dropbox = relatorio.coletar(cfg["pasta_dropbox"], cfg, buscar=False)
    return relatorio.montar(relatorio.pastas(cfg), cfg, local, dropbox, resultado.consulta)
