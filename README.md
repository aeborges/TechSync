# TechSync

Mantém os projetos do seu GitHub em dia com o seu computador: mostra o que está atrasado, o que falta enviar
e o que ainda não foi clonado, e resolve com um clique, sem risco para o que você está editando.

![Tela principal do TechSync](assets/ajuda/principal.png)

*As imagens deste manual usam dados fictícios.*

## O que é preciso

| Programa | Para quê |
|---|---|
| [Python 3.9 ou mais novo](https://www.python.org/downloads/) | rodar o TechSync (dispensável se você usar o executável) |
| [Git](https://git-scm.com/downloads) | obrigatório |
| [GitHub CLI](https://cli.github.com/) | recomendado: mostra os repositórios privados |

O TechSync não usa nenhum pacote Python além do que já vem com o Python.

## Primeiros passos

1. Para ver repositórios privados e poder enviar, abra um terminal e rode uma vez:

       gh auth login
       gh auth setup-git

2. Dê dois cliques em `TechSync.bat` (ou rode `python main.py`).
3. Na primeira abertura, informe a pasta dos projetos. O usuário do GitHub pode ficar em branco: vale a conta
   logada no GitHub CLI.

Sem o GitHub CLI também funciona: informe o nome de usuário e aparecem os repositórios **públicos**.

![Primeira configuração](assets/ajuda/configuracao.png)

A mesma explicação, com as imagens, está no botão **Ajuda** do programa (F1).

## A tela

Os quadros no alto contam os projetos por situação; clique em um para filtrar.

| Botão | O que faz |
|---|---|
| **Verificar** (F5) | consulta o GitHub (`git fetch`) e lê as pastas |
| **Atualizar** | baixa as novidades, somente por avanço rápido |
| **Commit…** | em um projeto por vez, faz o commit só dos arquivos que você marcar |
| **Enviar…** | mostra commits e arquivos e, depois da sua confirmação, faz o push |
| **Clonar** | baixa os repositórios que ainda não estão no computador |
| **Salvar relatório…** | grava um resumo em Markdown |

Com projetos selecionados na lista, os botões agem só neles; sem seleção, em todos os que se aplicam.
O **Commit…** é a exceção: exige um único projeto.

## Commit

**Os commits são feitos um por vez:** um projeto, um assunto, uma mensagem. De preferência, faça o commit no
VS Code (`Ctrl+Shift+G`) ou na ferramenta em que você está desenvolvendo, onde dá para testar e rever o código
antes. Use a tela do TechSync para ajustes simples.

![Tela de commit](assets/ajuda/commit.png)

1. Selecione o projeto e clique em **Commit…**
2. Marque os arquivos do assunto; arquivos novos vêm desmarcados.
3. Clique em cada arquivo para ver o que mudou.
4. Escreva a mensagem, confira o autor e confirme. O commit fica só no computador até você usar **Enviar…**

## Envio

![Confirmação do envio](assets/ajuda/envio.png)

## O que o TechSync garante

- Nunca faz commit sem você escolher os arquivos e confirmar. Nunca faz merge, rebase, push forçado, não
  reescreve o histórico, não descarta alterações e não apaga arquivo.
- Não faz commit durante conflito, merge ou rebase, nem se um arquivo mudar depois que você viu a lista.
  Os ganchos (hooks) que o projeto já tiver configurados no Git são respeitados.
- Não atualiza projeto com alterações sem commit, histórico divergente, trava do Git ou cópia em conflito do
  Dropbox dentro do `.git`.
- Só envia depois de mostrar o que vai e receber a sua confirmação. Se o projeto mudar nesse intervalo, o envio
  é recusado.
- Recusa fazer ou enviar commits com executáveis ou instaladores (pode ser desligado nas configurações) e pede uma conferência
  extra para arquivos com cara de senha ou chave (`.env`, `.pem`, `.kdbx`…). Essa checagem olha só o **nome**
  dos arquivos: não substitui a sua revisão.
- Não pede, não lê e não guarda senha nem token. O acesso é o do Git e do GitHub CLI do seu computador.
- Clonar não executa nada do que foi baixado.

## Configuração

Fica em um `.json` seu, fora da pasta do programa: `%APPDATA%\TechSync\config.json` no Windows,
`~/.config/techsync/config.json` no Linux. Tudo pode ser mudado pela tela de configurações.
Modelo: [config.exemplo.json](config.exemplo.json). A variável `TECHSYNC_CONFIG` aponta para outro arquivo.

| Campo | Significado |
|---|---|
| `github.usuario` | conta a listar; vazio usa a do GitHub CLI |
| `github.protocolo` | `https` ou `ssh`, para clonar |
| `github.incluir_arquivados` | mostrar repositórios arquivados |
| `pasta_projetos` | onde estão (e para onde vão) os projetos |
| `destino_clones` | subpasta de `pasta_projetos` para os novos clones |
| `pasta_dropbox`, `pasta_pendentes` | opcionais, usadas no relatório para comparar cópias |
| `pastas_agrupadoras` | pastas que só reúnem projetos (para o relatório) |
| `ignorar_pastas`, `ignorar_repositorios` | o que não olhar |
| `bloquear_envio_de_executaveis` | recusar, no commit e no envio, `.exe`, `.msi`, `.apk`, `.deb` etc. |
| `confiar_em_pastas_de_outro_usuario` | liga o `safe.directory=*` do Git; só para pastas que são suas |
| `tema` | `sistema`, `claro` ou `escuro` |

## Pelo terminal

    python verificar.py [--sem-rede]
    python sincronizar.py [--enviar] [--clonar] [--onde dropbox] [--aplicar]

Sem `--aplicar`, `sincronizar.py` só mostra o que faria.

## Se algo der errado

| Mensagem | O que fazer |
|---|---|
| "o Git não está instalado" | instale o Git e abra o TechSync de novo |
| "o GitHub não respondeu" em um projeto | confira a rede e o acesso: `git -C <pasta> fetch` mostra o motivo |
| "dubious ownership" | se a pasta é sua, ligue a opção de confiar em pastas de outro usuário |
| "limite de consultas sem login" | entre com `gh auth login` ou espere uma hora |

Quem usa SSH com chave protegida por senha precisa do agente SSH ativo: o TechSync nunca para para perguntar.

## Desenvolvimento

    python ci.py                 # todos os testes, com repositórios Git reais em pasta temporária
    py -3.9 tools/gerar_logo.py  # refaz o ícone (precisa do Pillow)
    py -3.9 tools/gerar_ajuda.py # refaz as imagens da ajuda (Windows e Pillow)

`gerar_exe.bat` cria `dist\TechSync.exe` (usa o PyInstaller). Executáveis não vão para o Git.

## Licença

[Apache 2.0](LICENSE): uso, cópia, modificação e distribuição livres, inclusive comercial, sem garantia.
A licença não concede direito sobre nomes e marcas.

**Créditos:** criado por André Eduardo Borges. Quem redistribuir o programa ou um derivado, mesmo para fins comerciais,
deve manter o crédito do arquivo [NOTICE](NOTICE).
