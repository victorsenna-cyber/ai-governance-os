# Publicação dos painéis no repositório

A cada cinco minutos o painel fica em `/srv/ordens/vigia-entregas/estado/`. O avisador grava a versão horária e o fechamento da véspera, após as 03h de Brasília, em `/srv/ordens/vigia-entregas/paineis-publicar/`. Essa caixa mantém a cópia durante atrasos de sincronia ou de publicação.

O publicador consulta o SHA de `refs/heads/main` na origem por `ls-remote`. Lê o commit e as árvores existentes pelo arquivo Git `objects/info/alternates`, que aponta para os objetos do clone mantido pela sincronia da VPS. O bare dedicado grava somente os blobs dos painéis alterados, as árvores do caminho e os commits que cria. Não há etapa de fetch, checkout ou índice. Um lote com dois painéis alterados produz dois commits, cada um com um único caminho, e um push. Esse push exige que o SHA remoto continue igual ao consultado. O cronograma de 15 minutos e o destino `40-operacao-rotinas/vigia-rotinas/PAINEL-AAAA-MM-DD.md` continuam os mesmos.

## Promoção com o publicador suspenso

A unidade existente já aponta para `/var/lib/vigia-paineis/git` e monta `/srv/governanca` para leitura. O vigia e a sincronia podem continuar rodando. Com o bare anterior já retirado, a operação prepara um bare vazio com o usuário, o endereço de escrita e a identidade Git autorizados. O bloco exige um destino novo e para no primeiro erro.

```sh
set -eu
bare=/var/lib/vigia-paineis/git
clone=/srv/governanca
test ! -e "$bare"
sudo install -d -o ordens -g ordens -m 0750 /var/lib/vigia-paineis
sudo -u ordens git init --bare --template= "$bare"
objetos=$(sudo -u ordens git -C "$clone" rev-parse --path-format=absolute --git-path objects)
sudo -u ordens test -r "$objetos"
printf '%s\n' "$objetos" | sudo -u ordens tee "$bare/objects/info/alternates" >/dev/null
origem=$(sudo -u ordens git -C "$clone" remote get-url --push origin)
sudo -u ordens git --git-dir="$bare" remote add origin "$origem"
for campo in user.name user.email; do
    valor=$(sudo -u ordens git -C "$clone" config --get "$campo")
    sudo -u ordens git --git-dir="$bare" config "$campo" "$valor"
done
```

Instale o código corrigido pelo fluxo de promoção. Com um painel pendente, meça `du -sh /var/lib/vigia-paineis/git` antes e depois de uma passada avulsa do serviço. Confira `journalctl -u vigia-publicar-paineis.service`, o SHA publicado e o caminho único em cada commit. Depois da sincronia, compare os bytes de um painel fechado na caixa com os do mesmo arquivo no clone; confira também `git -C /srv/governanca status --porcelain --untracked-files=all`. Com o aceite do operador, retome `vigia-publicar-paineis.timer`.

## Atraso e reversão

Saída 75 indica que o clone ainda não recebeu a ponta remota. A sincronia da VPS tenta recebê-la a cada minuto. O publicador tenta de novo na próxima passada. Se o atraso persistir, confira a unidade `governanca-sync-vps`. Um avanço concorrente da main recusa o push de todo o lote; a caixa conserva os arquivos. A repetição com conteúdo já publicado termina com zero publicações. Para suspender a mudança, pare o timer do publicador e mantenha a caixa externa e o vigia ativos.
