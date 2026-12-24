# Ferramentas do repositório

> 🔴 **Não editar aqui.** A fonte é a Governança, `90-templates/repo-cliente/ferramentas/`. O sincronizar da Governança copia a versão nova para cada repositório de cliente a cada rodada.

Este repositório funciona como a Governança: **a pasta no computador é o lugar onde se escreve, e o GitHub é a cópia que todos compartilham.** Três ferramentas fazem a ponte, e rodam sozinhas.

| Ferramenta | O que faz | Quando roda |
|---|---|---|
| `sincronizar.py` | confere dado sensível · guarda o que mudou · traz o que outra pessoa mudou no GitHub e junta (sem apagar nada de ninguém) · publica | **sozinha**, ao abrir e ao fechar cada conversa no Claude (hooks de `.claude/settings.json`); à mão quando quiser |
| `backup.py` | guarda uma cópia do repositório **neste computador, fora da pasta** (`<pasta do usuário>/Backups-repositorios/<nome>.git`): o estado daqui, a main do GitHub como chegou e uma etiqueta por dia. Só acrescenta: se alguém reescrever a história, o antigo fica | **sozinha**, dentro de cada sincronia; à mão com `--marco "motivo"` antes de uma mudança grande |
| `verificar.py` | o gate: recusa CPF, senha, chave, salário com valor e conta bancária; aponta arquivo que ninguém acha pelo `CLAUDE.md`, pasta fora do índice, caminho citado que não existe, e mudança sem registro no `STATUS.md` | dentro do `sincronizar.py` (só os vetos) e à mão (completo) |

## Como rodar à mão

```
python3 <pasta-das-ferramentas>/sincronizar.py
python3 <pasta-das-ferramentas>/verificar.py
```

No Windows, `py` no lugar de `python3`.

## O que precisa estar instalado

**Git** e **Python 3**. Sem Python, os hooks avisam *"este computador não está sincronizando"* ao abrir a conversa, e nada do que se escreve aqui chega ao GitHub. No Windows: `winget install -e --id Python.Python.3.12` (ou python.org, marcando *Add Python to PATH*). No Mac, o Python vem junto com o Git.

## Voltar atrás

Mudança que deu errado e não dá para desfazer rápido: pedir ao Claude *"volta o arquivo X (ou o repositório) para como estava ontem"*. Os comandos estão em `python3 <pasta-das-ferramentas>/backup.py --voltar`, e o que o backup tem, em `--estado`. A volta entra como mudança nova: nada se apaga do histórico.

## Quando a sincronia avisa

- **Dado sensível:** nada foi publicado. Tirar o dado do arquivo (ele mora no banco de dados, com o contador ou com o advogado) e fechar a conversa de novo.
- **Conflito:** duas pessoas mudaram a mesma linha. A mescla foi desfeita e nada se perdeu. Pedir ao Claude: *"resolve o conflito da sincronia mantendo as duas versões"*.
- **Linha que precisa citar um padrão de propósito** (um exemplo de formato, por exemplo): acrescentar `verificar:ok` num comentário da linha.

**Trava:** `sincronizar.py` e `backup.py` não fazem nada quando a pasta ainda mora dentro da Governança, sem git próprio (a raiz do git seria a da casa, e a sincronia publicaria a Governança inteira).

## versionar.py — a versão do kernel, com o autor

Toda mudança de **estrutura** do repositório (o padrão: `CLAUDE.md`, `AGENTS.md`, `README.md`, `EXCECOES-DA-CASA.md`, `.claude/`, `metodos/`, `modelos/`, `processos/`, `20-areas/`, `30-processos/`; o repositório pode trocar a lista no `.versionamento.json`, campo `estrutura`) ganha versão em `VERSOES.md`, com o autor: o **dono** (campo `dono` do `.versionamento.json`) ou **Continuum**.

- Quem mudou escreve a entrada: `## vN · <data> · <autor>`, os arquivos e o que mudou e por quê, logo abaixo da linha marcada.
- O `sincronizar.py` chama o `versionar.py` antes do commit. Sem entrada nova, ele abre a versão com os arquivos e o autor, marca a descrição como pendente, e o commit sai com "· por <autor>".
- O autor é quem roda: a Governança passa `--autor Continuum`; sem ele, o dono. A pasta das ferramentas não conta como estrutura do repositório.
- À mão: `python3 versionar.py --ver` mostra o que seria registrado, sem gravar.

## cli/ — barra de consumo e painel de agentes do Claude Code

A mesma barra e os mesmos cartões de agentes que a Continuum usa, para o Claude Code do computador de quem usa o repositório: `statusline.py` (modelo, % da janela de 5 h e da semana, limite por modelo, tokens por modelo), `painel-lateral/` (subagentes em cartões; `/painel`) e `instalar-cli.py` (`--ver`, `--desfazer`; guarda cópia do que troca; só mexe em `~/.claude`). Orientação para o usuário em `cli/LEIA-ME.md`. **Só se instala a pedido de quem usa o computador.** A fonte é esta pasta: mudou a barra ou o painel do {{OPERADOR}} (`~/.claude/statusline.py`, `~/.claude/mods/painel-lateral/`), copia-se para cá na mesma tarefa, sem os tipos gerados (`.claude-plugin/types/`).
