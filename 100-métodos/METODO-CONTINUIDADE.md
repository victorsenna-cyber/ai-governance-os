# MÉTODO — CONTINUIDADE (rotina que para, avisa; silêncio não é estado)

> **Tipo:** método · secundário: política (§4 severidade, §9 promessa), gate (§11) · **Alçada:** {{OPERADOR}} · **Vigência:** 🟡 provisório até um ensaio de queda real passar no servidor e 30 dias de medição fecharem (`CLAUDE.md` §7.1, item 4)
> **Por que existe:** uma credencial de servidor venceu e três rotinas pararam por dias seguidos com a vigia de pé e o canal de aviso entregando. Ninguém foi avisado, porque cada peça provava que estava *viva*, nenhuma provava que *entregava*. Esse caso é o **caso 0** citado abaixo.
> **Peças que este método governa:** `40-operacao-rotinas/ferramentas/vigia-rotinas/` (motor, catálogo de rotinas, aviso) · o sinal de vida de fora do servidor · a tela e o push do sistema (`980-web-design/`). Ele não cria um vigia novo: dá a régua aos que existem.
> **O nome:** continuidade é o que a {{EMPRESA}} vende quando deixa algo rodando para alguém; rotina que cai calada por uma semana é a negação disso. Por isso o método leva o nome do produto, e não o da ferramenta.

---

## 1. O princípio

**Silêncio não é estado.** Rotina que não prova que entregou está parada. Quem prova é ela; quem cobra a prova fica fora dela.

Oito leis, cada uma paga pelo caso 0:

1. **Prova de entrega, não de vida.** Serviço ativo, laço girando e saída 0 não provam nada. Prova é o efeito útil, com hora: o delta incorporado, a ordem respondida, o arquivo publicado. *(No caso 0, os serviços ficaram ativos o tempo todo, sem um reinício, com dezenas de milhares de erros de autenticação no log.)*
2. **Ausência de prova dispara.** O alarme nasce de quem não ouviu, não de quem caiu. Rotina que depende de evento (ordem, lead, upload) ganha **sonda**: um evento sintético, em prazo fixo, que percorre o caminho inteiro. "Janela vazia conta como entregue" só vale com a sonda verde. *(No caso 0, uma rotina de ordens marcou centenas de entregas por dia sem receber ordem nenhuma.)*
3. **Controle sem coletor é falha aberta, com data.** "A instrumentar" não é repouso. Toda linha do catálogo sem coletor tem dono e data; vencida a data, alerta. Rotina nova não sobe sem linha e sem coletor. *(No caso 0, a rotina que caiu estava no catálogo como vigiada, sem coletor, e por isso fora de todo alerta; o mesmo valia para mais da metade das linhas vigiadas.)*
4. **A sonda anda pelo caminho da rotina.** Mesma credencial, mesmo host, mesma rota. Sonda por atalho não conta. *(No caso 0, o canário do modelo usava uma chave de API, que seguia boa, e ficou verde a semana inteira; as rotinas usavam o login, que tinha vencido.)*
5. **Credencial tem data, e a data é rotina.** Tudo o que vence ou esgota entra no catálogo com a data lida da fonte e aviso antes. *(A data do vencimento estava escrita no arquivo do login. Ninguém a lia.)*
6. **O canal não divide ponto de falha com a peça vigiada, e o vigia tem vigia.** Host, credencial, número e modelo: o aviso de uma queda sai por caminho que não passa pelo que caiu.
7. **Alerta máximo não se cala sozinho, e diz a causa.** Não espera janela de silêncio, não se agrupa, não vira "continuado", não fecha sem prova de retorno. E fala a língua do dono: o que parou, desde quando, o que isso segura, o que fazer. *(No caso 0, avisos foram calados pela regra "já avisei ontem", e o que saiu dizia só "1 obrigação ausente no destino".)*
8. **"Avisado" é recibo, e todo caminho até o {{OPERADOR}} é rotina.** Quem vê uma rotina parada (varredura, agente, task) abre o incidente no canal de alerta, no mesmo ato; escrever "avisado" no `STATUS.md` sem o recibo de entrega apontável é silêncio com registro. E cada caminho que leva coisa a ele (aviso, cartão de decisão, fecho do dia, resposta de ordem) tem prova de que chegou e prazo, como qualquer rotina. *(No caso 0, uma varredura viu o login vencido e anotou "avisado", sem envio; e a tela de decisões estava sem receber cartão novo havia semanas.)*

O contrapeso da lei 7 é a §4: **máximo é raro por construção.** Tudo o que não é máximo fica fora do bolso do {{OPERADOR}}.

## 2. O que é vigiado

**Toda rotina, da casa e de cliente.** Rotina é o que roda sem alguém apertar: serviço, timer, task agendada, rotina na nuvem, Action, cron de banco, webhook. A fonte única é o catálogo de rotinas em `40-operacao-rotinas/ferramentas/vigia-rotinas/`.

| Classe | O que é | A prova | O que dispara |
|---|---|---|---|
| **A · laço** | serviço contínuo (contexto, ordens, atendente) | último ciclo **útil**, com o efeito feito | prazo de silêncio vencido · taxa de erro no log |
| **B · horário** | timer, task, rotina na nuvem, Action | o artefato da janela, lido no destino | janela vencida sem artefato |
| **C · evento** | ordem, lead, upload, webhook | origem contra destino **e** a sonda | item sem destino · sonda vermelha |
| **D · validade** | login, token, chave, domínio, certificado, cota, saldo, disco | a data ou o teto, lidos da fonte; sem data, sonda de uso | antecedência (§8) · vencido |
| **E · o vigia e os caminhos até o {{OPERADOR}}** | o próprio motor, o juiz de fora, cada canal de aviso, a tela de decisões, o fecho do dia, a resposta de ordem | batimento lido de fora · o resumo das 9h entregue · o item publicado e lido no destino | batimento parado · resumo que não chegou · cartão aberto que não chegou à tela · decisão vencida |

Cada linha do catálogo declara, além do que já tem: **severidade** (§4) · **prazo de silêncio** em minutos · **sonda**, se é de evento · **depende de** (credencial e host) · **conta**, se é de cliente · **visível ao cliente** (sim ou não) · **coletor até** (a data da lei 3) · **contenção**, se o {{OPERADOR}} autorizou alguma.

**"Depende de" serve para avisar a raiz, não os galhos.** Caiu uma credencial: sai um aviso, com a causa e a lista do que ela segura. Nunca um aviso por rotina afetada.

**Inventário é rotina também.** Uma vez por dia o vigia compara o que roda de fato (unidades e timers dos servidores, agendador do sistema operacional, rotinas da nuvem, Actions, cron do banco) com o catálogo. O que roda e não está lá é **rotina órfã**: alerta alto.

## 3. A mensagem

Todo aviso tem cinco linhas, nesta ordem, sem código da casa:

1. **O que parou** (a entrega, no nome que o dono usa).
2. **Desde quando** (hora do último efeito útil).
3. **O que isso segura** (rotinas e contas afetadas, pelo nome).
4. **A causa**, ou "causa ainda não lida".
5. **O ato** (quem faz o quê; o comando ou o link).

"N ocorrências", "sem prova: 7" e "obrigação ausente no destino" reprovam.

## 4. Severidade

| | **S1 · MÁXIMO** | **S2 · ALTO** | **S3 · PAINEL** |
|---|---|---|---|
| **É quando** | para ou atrasa entrega a cliente, resposta a lead ou o canal de comando do {{OPERADOR}} · toca dinheiro, backup ou segurança · credencial vencida ou a 3 dias · o vigia ou um canal mudo | rotina interna degradada, sem efeito para fora ainda · credencial a 14 dias · coletor com a data vencida · rotina órfã | todo o resto |
| **Sai por** | todos os canais, na hora, a qualquer hora | push e mensageiro, uma vez; repete às 9h enquanto aberto | só o resumo das 9h e a tela |
| **Repete** | 15 min, 30 min, 1 h, depois a cada 2 h, até o "vi" | uma vez por dia | não |
| **Fecha com** | prova de retorno, e sai o "voltou" com a duração | prova de retorno | prova de retorno |

- **Orçamento do máximo:** em operação estável, até 2 por semana. Passou disso, o catálogo está errado, e a correção é a primeira tarefa.
- **S1 falso é defeito, não ruído tolerado:** corrige-se a linha do catálogo na mesma tarefa.
- **S2 sem "vi" em 24 h sobe uma vez, junto:** um S1 só, "N avisos altos sem dono", com os nomes.
- **O resumo das 9h é o único toque diário:** o que está em S2 e S3, pelo nome, e as decisões que esperam o {{OPERADOR}}, com as vencidas na frente.
- **Alerta crônico é defeito.** Linha que fica em falta três dias seguidos ou se conserta ou muda de classe, com o porquê. Painel com muitas linhas vermelhas todo dia ensina a não olhar.
- **De noite (22h às 7h):** o primeiro aviso de S1 sai por tudo; a repetição só por push, Telegram e e-mail. *(Default, hipótese: o {{OPERADOR}} muda o horário quando quiser.)*

## 5. Canais

| Canal | Passa por | S1 | S2 | S3 |
|---|---|---|---|---|
| **Push do sistema** (PWA) | banco e função do backend, serviço de push do aparelho | sim, fixo na tela, com o botão "Vi" | sim | não |
| **Mensageiro do {{OPERADOR}}** (WhatsApp) | servidor, API do mensageiro, o número de automação | sim, fora da represa e da janela | sim | o resumo das 9h |
| **Telegram** | backend direto à API do Telegram | sim | não | não |
| **E-mail** | backend direto ao provedor | sim | não | não |
| **Agenda do {{OPERADOR}}** | calendário | renovação de credencial, com 30 dias | — | — |
| **Tela Continuidade** | o sistema | tudo, por severidade, com histórico | | |

**Regra de redundância:** S1 sai por pelo menos dois canais em dois domínios de falha, e ao menos um não passa pela peça que caiu. Caiu o servidor inteiro: push, Telegram e e-mail saem do backend. Caiu o backend: o mensageiro sai do servidor.

**Canal afogado não é canal.** Quando o privado do {{OPERADOR}} recebe centenas de mensagens de máquina por quinzena, a maioria cartões e lembretes que ele não responde, alerta real ali é mais uma linha. Por isso: (1) o mensageiro nunca é o único canal do S1; (2) mensagem de máquina ao {{OPERADOR}} fora do resumo das 9h só existe se for S1, S2 ou retorno de ordem dele, e o resto de cada método (retenção, lembrete, código sem dono) entra no resumo; (3) **ruído do canal** é número do método: mensagens de máquina por dia no privado dele, com teto de 10 fora de S1 *(teto default, hipótese)*. Acima do teto, o canal sai da conta da redundância até baixar.

## 6. Reconhecimento e escalada

- **"Vi" não fecha.** O toque no push, o "vi" no mensageiro ou no Telegram e o clique na tela param a repetição por 4 horas. Só a prova de retorno fecha.
- **Sem "vi" em 1 hora:** a casa executa a **contenção** escrita na linha do catálogo, e só ela (religar o serviço, trocar para a credencial reserva, segurar a fila de saída). Contenção é infraestrutura: vale a que o {{OPERADOR}} autorizou naquela linha (lista fechada, item 5). Sem autorização, a casa prepara o ato e diz qual é.
- **S1 de rotina de cliente, aberto além do prazo prometido (§9):** o aviso ao cliente nasce pronto, na forma do §3, e vai ao {{OPERADOR}} para sair (item 3). O cliente sabe por nós antes de descobrir sozinho (`00-core/CULTURA.md`).
- **Todo S1 fechado deixa uma linha** em `40-operacao-rotinas/continuidade/INCIDENTES.md`: causa, duração, tempo de detecção (do fato ao aviso), o que mudou no catálogo. Os números do método saem daí: **tempo de detecção**, **S1 por semana**, **S1 falso**, **fatia do catálogo com coletor**.

## 7. Quem vigia o vigia

Dois juízes, em casas diferentes, um olhando o outro:

1. **O vigia de entregas** (servidor) julga a prova rica: origem contra destino, janelas, sondas. A cada passada manda um batimento ao juiz de fora.
2. **A sentinela** (backend, cron do banco) julga o silêncio: batimento que não chegou no prazo é S1, e ela avisa sem passar pelo servidor. Ela também guarda os incidentes e as assinaturas de push.
3. **O vigia lê a sentinela:** última rodada dela velha é S1, pelo mensageiro.
4. **O resumo das 9h chega todo dia, mesmo com tudo verde** ("N de N em dia"). É o homem-morto humano: dia sem resumo é o vigia mudo, e o {{OPERADOR}} sabe sem ninguém avisar.

## 8. Credencial e tudo o que vence

- **Registro:** `40-operacao-rotinas/continuidade/credenciais.tsv`: nome, onde mora, de onde se lê a data, quem ela segura, como se renova (ponteiro para o roteiro de infraestrutura), quem renova. **Nunca o valor.**
- **Antecedência:** 30 dias, evento na agenda e S3 · 14 dias, S2 · 7 dias, S2 todo dia · 3 dias, S1 · vencida, S1.
- **Sem data legível:** declara-se "sem data" e ganha sonda de uso, de hora em hora, pelo caminho da rotina (lei 4).
- **Cota e saldo são validade:** limite de uso do modelo, saldo de API, crédito de executor, disco. O teto entra como data.
- **Renovar é ato do {{OPERADOR}}** (item 5) enquanto ele não autorizar a contenção da linha. O que a casa faz sozinha: avisar a tempo, deixar o roteiro pronto e pôr o evento na agenda.

## 9. O cliente

**O que ele vê.** Na área dele do sistema, a tela **Rotinas**: cada rotina que roda para ele, pelo nome da entrega, com estado (em dia · atrasada · parada), última entrega, próxima prevista e o histórico de paradas com a duração. Só as linhas com "visível ao cliente". Nunca: log, credencial, nome interno, outra conta, a casa por dentro (a regra do documento por leitor: o cliente lê só o que é dele).

**O que ele recebe.** Aviso só de S1 em rotina dele que o afeta, e o "voltou". Forma do §3, sem a linha técnica da causa quando ela é nossa por dentro: diz-se o que parou, desde quando, o que estamos fazendo e a previsão. Mensagem e push a cliente são item 3: saem pelo ✅ do {{OPERADOR}} até ele aprovar o molde fixo e promover a classe.

**O que se promete, por escrito.** Nunca disponibilidade, nunca "não cai". Promete-se **ciência**:

> *Cada rotina que opera para você tem uma entrega e um prazo declarados. Se uma delas deixar de entregar, nós sabemos em até [15 minutos] e você é avisado por nós em até [4 horas úteis], com o que parou, desde quando, o que estamos fazendo e a previsão de retorno. O estado de cada rotina fica na sua área do sistema, a qualquer hora.*

- **Os números entre colchetes são `n=0`.** Só entram em proposta ou contrato depois de 30 dias medidos em `INCIDENTES.md`, com o pior caso dentro do número.
- **Fora da promessa, dito na mesma página:** queda de terceiro (plataforma de anúncio, mensageiro, provedor) não é falha nossa de entrega; avisar dela é.
- Redigir a cláusula vale; pôr em contrato é item 2.

## 10. Onde entra na oferta

**Continuidade é camada, não produto.** Entra como linha de escopo em tudo o que deixamos rodando sozinho para o cliente: sistema, repositório de governança, agente, automação de assessoria e site de conversão (o lead do formulário chegar é rotina). Na proposta, mora nas condições de validade (`METODO-ANCORAGEM-DE-PROPOSTA.md`): é o que sustenta a mensalidade depois da montagem.

O nome no catálogo e o preço são do {{OPERADOR}} (item 1; produto novo é sempre dele).

## 11. Régua de veto

Reprova sozinho (`METODO-GATE-DE-CONGRUENCIA.md` §3):

- **V-CONT-1** rotina no ar sem linha no catálogo.
- **V-CONT-2** linha vigiada sem coletor e sem data, ou com a data vencida.
- **V-CONT-3** prova que mede vida (serviço ativo, laço, saída 0) e não entrega.
- **V-CONT-4** rotina de evento com vazio valendo entrega e sem sonda; sonda por credencial, host ou rota que não é a da rotina.
- **V-CONT-5** S1 calado: em janela de silêncio, agrupado, represado, "continuado" ou fechado sem prova de retorno.
- **V-CONT-6** aviso sem o nome da rotina, sem causa ou sem ato.
- **V-CONT-7** S1 por um canal só, só por canal que passa pela peça caída, ou contando como canal um que está acima do teto de ruído.
- **V-CONT-8** credencial com validade fora do registro, ou valor de credencial em arquivo, aviso ou tela.
- **V-CONT-9** vigia sem batimento lido de fora, ou dia sem o resumo das 9h.
- **V-CONT-10** promessa de continuidade com número não medido, ou promessa de disponibilidade.
- **V-CONT-11** log, credencial, nome interno ou outra conta na tela do cliente; aviso a cliente sem o ✅ do {{OPERADOR}} enquanto for item 3.
- **V-CONT-12** S1 falso ou linha em falta por três dias sem correção do catálogo.
- **V-CONT-13** rotina parada vista por varredura, agente ou task e registrada só em arquivo; "avisado" sem recibo de entrega apontável; caminho até o {{OPERADOR}} (cartão de decisão, fecho, resposta de ordem) sem prova de chegada.

## 12. O que este método não cobre

- **Consertar.** Ele faz saber, a tempo e a quem. O conserto é da árvore do assunto.
- **Disponibilidade contratada.** Não vendemos tempo no ar.
- **Lead sem resposta e mensagem retida:** têm régua própria (método de retenção, vigia de saída). Aqui entram como rotinas do catálogo, não como regra de conversa.
- **Segurança:** incidente de segurança abre o procedimento de resposta a incidente antes de qualquer coisa.
- **Conversa viva no follow-up:** é outro método, de toque de continuidade com o lead. O nome é parecido; o assunto, outro.
