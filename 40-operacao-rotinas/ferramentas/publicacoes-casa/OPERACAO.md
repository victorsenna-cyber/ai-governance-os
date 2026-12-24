# Publicações periódicas da casa

`publicacoes-casa.timer` verifica a `main` a cada cinco minutos na VPS. O checkout de trabalho pertence ao serviço. Projetos e finanças publicam suas réplicas privadas no Supabase quando mudam as entradas da respectiva rotina ou vira o dia em Brasília. A agenda reconcilia o índice e os PDFs no bucket privado quando muda a sua origem. Cada rotina confirma a sua publicação separadamente. A campanha começa desligada. Os quatro workflows ficam disponíveis para invocação manual na `main`. A invocação manual de campanha informa onde consultar o executor.

## Instalação pelo operador da VPS

Use uma revisão publicada e a conta `ordens` com leitura do repositório. O checkout do publicador precisa ser exclusivo. Preservar seu diretório de estado durante uma atualização mantém os recibos e as reservas.

1. A partir da raiz da revisão publicada, instale os arquivos e faça o clone inicial. A URL SSH abaixo pode usar o alias de leitura já autorizado para a casa. Confira o acesso do usuário de serviço antes de habilitar o timer.

```sh
src=40-operacao-rotinas/ferramentas/publicacoes-casa
sudo install -d -m 0755 /opt/publicacoes-casa
sudo install -m 0644 "$src/publicar.py" "$src/campanha.py" "$src/fontes.sparse" "$src/entradas.json" /opt/publicacoes-casa/
sudo install -m 0644 "$src/publicacoes-casa.service" "$src/publicacoes-casa.timer" /etc/systemd/system/
sudo install -d -m 0750 -o ordens -g ordens /var/lib/publicacoes-casa
sudo -u ordens env GIT_TERMINAL_PROMPT=0 git ls-remote --exit-code git@github.com:<conta>/<repositorio>.git refs/heads/main
sudo -u ordens git clone --no-checkout --single-branch --branch main --filter=blob:none git@github.com:<conta>/<repositorio>.git /var/lib/publicacoes-casa/fonte
```

2. Provisione `/etc/governanca/publicacoes-casa.env` com permissão 0600 e dono root, pelo canal de segredos da casa. As três rotas internas reutilizam `FINANCAS_SYNC_TOKEN`; os painéis também usam `FINANCAS_SUPABASE_URL` e `FINANCAS_SUPABASE_KEY` da configuração aprovada. Mantenha `PUBLICACOES_CAMPANHA_ATIVA=0`. Esta instalação dispensa credencial de campanha.
3. Rode o ensaio sintético na pasta do código no clone descartável com `python3 -B -X utf8 -m unittest -v teste_publicacoes`. Confira as unidades com `systemd-analyze verify "$src/publicacoes-casa.service" "$src/publicacoes-casa.timer"`. Após a promoção da revisão com os quatro gatilhos manuais, execute a primeira publicação interna e habilite o relógio.

```sh
sudo systemctl daemon-reload
sudo systemctl start publicacoes-casa.service
sudo systemctl enable --now publicacoes-casa.timer
systemctl list-timers publicacoes-casa.timer
```

Se o primeiro serviço falhar, confira os recibos das quatro rotas antes de prosseguir. Um erro em finanças, por exemplo, preserva o recibo anterior de finanças e permite que a agenda termine. Em caso de falha parcial da agenda, a rotina fará nova reconciliação na próxima passada. O código confere o conjunto de PDFs presentes contra os caminhos da árvore Git antes de permitir uma remoção no índice remoto.

## Contrato do vigia

Arquivos JSON atômicos em `/var/lib/publicacoes-casa/`. Os nomes são `projetos-painel.json`, `financas-painel.json`, `agenda-pdfs.json` e `disparo-campanha.json`. Cada um contém `rotina`, `estado`, `em` UTC, `revisao` inspecionada (nula quando a fonte falha), `revisao_anterior` e `ultimo_sucesso`. Este último é nulo até haver sucesso e preserva `revisao`, `revisao_anterior` e `em` do ato. O par permanece disponível nos ciclos posteriores. O recibo técnico contém metadados, sem dados das contas.

| Recibo | Perfis do catálogo | Prova a comparar no destino |
|---|---|---|
| projetos-painel | gha-projetos-painel e gha-projetos-push | Payload recomposto da revisão e chaves efetivamente servidas pelo painel de projetos. |
| financas-painel | gha-financas-painel e gha-financas-push | Data e agregados recomputados contra leitura do painel financeiro. |
| agenda-pdfs | gha-agenda-pdfs | Índice esperado e bytes baixados no bucket privado. Use o par de revisões do sucesso ou o inventário completo para recompor a janela. |
| disparo-campanha | gha-disparo-campanha | Desligada por decisão; se autorizada posteriormente, elegibilidade da task, aceite do executor e desfecho da task/campanha pausada. |

`ok` significa que o publicador retornou sucesso. `sem_mudanca` registra a conferência da revisão. `erro` pede inspeção e nova tentativa da rota interna. Recibo ausente ou antigo indica falta de cobertura. O vigia mantém a conferência material no destino.

## Campanha e conciliação

Por desenho, a rotina externa recebe IDs de tarefas, prepara objetos **pausados** na conta de anúncios e abre cartão interno para o responsável. O prompt que roda na nuvem fica fora do repositório. A autorização para religar o disparo cabe ao {{OPERADOR}}. Para a reativação aprovada, o operador fornece `ROTINA_CAMPANHA_TOKEN` e define `PUBLICACOES_CAMPANHA_ATIVA=1` no ambiente do serviço. A primeira passada grava `marco_inicial`. A partir da seguinte entram as adições ainda presentes na fila, com os dois campos literais aprovados. A autorização para ativar um anúncio continua separada. A fila anterior ao marco pode ser auditada para uma decisão explícita.

O serviço mantém `controle-campanha.json` e a trava `publicacoes.lock` no diretório de estado. Uma reserva durável precede o único POST. O retorno 200 prova aceite do executor. A marca `aguarda_conciliacao` conserva uma operação ambígua após reinício. Para resolver, confronte a operação com o recibo do executor externo. Com autorização, registre a decisão e o SHA-256 da prova já arquivada pela casa. Ambos os comandos de conciliação encerram a tentativa localmente e dispensam novo POST.

```sh
sudo -u ordens python3 -B /opt/publicacoes-casa/publicar.py --conciliar aceito --operacao ID_DA_RESERVA --prova-sha256 SHA256_DA_PROVA
# Se a decisão documentada for encerrar sem execução, utilize --conciliar dispensado.
```

## Pausa e reversão

Pare primeiro o relógio com `sudo systemctl disable --now publicacoes-casa.timer`. Aguarde o término de uma execução em andamento e preserve a pasta de estado. Para reverter o código, reinstale a versão anterior ou desinstale as unidades e execute `sudo systemctl daemon-reload`. A reversão completa dos YAMLs restaura gatilhos automáticos de Actions e volta a depender da cota. Durante o bloqueio de minutos, mantenha os YAMLs manuais. Para uma publicação de contingência futura, suspenda o timer antes de usar o workflow manual e confira o destino antes de retomá-lo.
