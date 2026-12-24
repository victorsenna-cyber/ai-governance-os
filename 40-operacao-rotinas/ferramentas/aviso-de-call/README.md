# Aviso local de call

Uma execução lê um arquivo iCalendar e atualiza dois arquivos JSON locais. A
CLI usa Python 3.11 ou superior, `python-dateutil` e dados IANA para
`America/Sao_Paulo` no sistema ou no pacote `tzdata`.

```sh
python3 -B -X utf8 aviso_de_call.py --ical agenda.ics --estado local/estado.json --saida local/avisos.json
python3 -B -X utf8 -m unittest -v teste_aviso_de_call
```

Os caminhos são relativos ao diretório de execução. Para replay com uma
fixture, use `--agora 2026-12-10T10:00:00-03:00`.

## Avisos e arquivos

- O resumo sai em um dia com calls entre 07h00 inclusive e 07h05 exclusive,
  em Brasília. Traz horário, título, convidados com nome disponível, objetivo
  em uma linha e link. O objetivo usa a primeira linha útil da descrição,
  com o título como alternativa.
- O aviso individual sai entre 35 e 30 minutos antes do início, incluindo as
  duas bordas. Traz os dados da call e a senha da sala quando identificada
  em uma linha da descrição. O par UID e instante UTC identifica o aviso.
  Uma mudança real de horário gera outro aviso na nova janela.
- Com `--folhas folhas.json`, o JSON associa o UID ao caminho do PDF, por
  exemplo `{"call-sintetica":"folhas/exemplo.pdf"}`. Caminhos relativos
  partem do diretório do índice. A CLI verifica existência, extensão e o
  prefixo de PDF. Uma folha indisponível resulta em `"marcador_folha":
  "sem folha"`, inclusive se o índice estiver ausente ou ilegível.
- Uma leitura ausente, ilegível ou inválida inicia a contagem de falha. Na
  primeira observação a partir de 30 minutos, a CLI gera um único
  `aviso de call fora do ar`. Uma leitura válida, inclusive de agenda vazia,
  encerra o período.

A saída tem `formato` e a lista acumulada `avisos`, com `id`, `tipo` e
`gerado_em` por item. O estado é o registro persistente que permite
reconstruir a saída. Preserve o estado entre rodadas e use os IDs para consumo
incremental. A substituição dos arquivos é atômica, com gravação do estado
primeiro. Uma trava por estado protege contra execuções concorrentes.

O stdout informa `leitura` e `novos`. Uma rodada que registra falha de iCal
continua retornando código 0. Erro de argumentos retorna 2. Erro de estado,
trava ou gravação local retorna 1.

## iCalendar

Eventos de dia inteiro e eventos cancelados ficam de fora. Um `ATTENDEE`
qualifica o evento mesmo sem nome de exibição. A saída usa apenas o `CN` do
convidado. Links HTTP(S) qualificam quando aparecem em campos de conferência,
em linha de descrição rotulada como link de reunião ou apontam para um
serviço reconhecido, como Meet, Zoom, Teams, Webex, Whereby ou Jitsi.

O leitor aceita UTC, `TZID` IANA e horários flutuantes, interpretados em
Brasília. Suporta `RRULE` horária, diária, semanal, mensal e anual,
`RDATE`, `EXDATE` e exceções individuais por `RECURRENCE-ID`, incluindo
cancelamento e remarcação. Para regras duplicadas escolhe a maior
`SEQUENCE` e, em empate, a última versão no arquivo. A expansão segue o
`dateutil`. Definições de fuso personalizadas em `VTIMEZONE`, recorrências
por minuto ou segundo, `RDATE` de período, `EXRULE` e
`RECURRENCE-ID;RANGE` ficam fora do subconjunto implementado.

## Condições para ativação

Ligar a rotina é ato de infraestrutura compartilhada: pede a palavra do
operador. Em ambiente autorizado, o processo que disponibiliza o iCal deve
entregar um arquivo local completo.
Use diretório persistente e de acesso restrito para iCal, folhas, estado e
saída, pois podem incluir dados de reunião. Execute a CLI a cada cinco minutos,
com relógio sincronizado e cadência que cubra as janelas acima. O futuro
consumidor da saída deve registrar quais IDs já tratou.
