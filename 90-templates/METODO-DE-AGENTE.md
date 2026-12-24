# MÉTODO — <NOME DO AGENTE> (<uma linha: o que ele faz, para quem>)

> **Molde único de método de agente (alçada {{OPERADOR}}).** Todo agente que a casa roda (rotina agendada, gatilho por evento, agente de conversa, executor, coletor) vira método, porque agente que precisa ser replicado depois, para um cliente ou para outra frente nossa, só se replica se o mecanismo, as réguas e as iterações estiverem escritos. Copie este arquivo para `100-métodos/METODO-<AGENTE>.md`, apague este bloco e preencha as doze seções. **Agente sem método não existe como agente: existe como script solto.** Regra Nº 1 do `CLAUDE.md` §8: o método sai roteado na mesma tarefa (arquivo, linha na árvore, linha no mapa do `CLAUDE.md` §7, `STATUS.md`, régua na tabela do `METODO-GATE-DE-CONGRUENCIA.md` §3).
> **Como se preenche:** fato lido do código, do arquivo de configuração e do registro datado, nunca de memória; cada fato com o caminho. O que ainda não foi lido ou não existe se escreve **"não verificado"** ou **"não existe"**, nunca se omite. Divergência entre dois arquivos vai para a seção 11, com a data em que foi vista e o que foi feito.
> **Exemplo de seção já no molde:** `100-métodos/METODO-ANALISE-DIARIA-DE-CAMPANHA.md` §9-bis (replicar: da casa × da conta, passo a passo, testes, o que nunca vai junto).

---

> **Tipo:** método · **Instituído:** AAAA-MM-DD · **Alçada:** {{OPERADOR}} · **Vigência:** 🟡 provisória até <o critério de graduação: o que precisa acontecer, quantos dias de uso real> (`CLAUDE.md` §7.1, item 4) | ✅ vigente desde AAAA-MM-DD
> **Estado do agente:** `no ar` · `desligado` · `só em teste` · `desenhado, não construído` · `desativado`. **Data da leitura do estado e de onde veio** (arquivo, comando, linha). Estado lido do repositório é o declarado; o que só a máquina onde roda confirma (servidor, nuvem, agendador) se marca *"declarado, não confirmado na máquina"*.
> **Pedido de origem ({{OPERADOR}}, data):** *"…"* (a fala que pediu o agente, com a fonte).
> **Fontes e ferramentas:** código (caminhos) · configuração · registros e logs · plano de origem · molde da task, se houver.

## 1. Tipo e estado
Em uma frase, o que é (agente de conversa · rotina agendada · gatilho por evento · executor · coletor) e se está no ar. Quem é o dono e quem o ouve. Qual a diferença para o vizinho mais próximo (para ninguém confundir com outro método).

## 2. O que o agente faz e o que nunca faz
Duas listas, sem adjetivo. **Faz:** verbos mensuráveis, na ordem em que acontecem. **Nunca faz:** o que está vetado em código (com o caminho do veto) separado do que é regra escrita sem trava (marcado como *regra sem mecanismo*, e vira defeito a corrigir).

## 3. Onde roda e como é ligado
Tabela: **onde** (PC, servidor, rotina na nuvem, GitHub Actions, agendador do sistema) · **o que dispara** (serviço contínuo, horário, gatilho de evento, ordem do {{OPERADOR}}, `depende_de` de outra task) · **como liga** · **como desliga** (o freio: flag, arquivo de pausa, desligar o serviço) · **o que quebra se a máquina estiver fora**. Ligar infraestrutura compartilhada é item 5 da lista fechada: se o método o toca, diz qual ato é do {{OPERADOR}} e qual o pedido dele já autoriza (estado final nomeado, `CLAUDE.md` §5.2).

## 4. Modelo, reserva e custo
Qual modelo faz cada passo (Haiku lê, o modelo forte decide, Sonnet executa) e por quê. **Quem paga:** conversa com cliente = chave de API própria; assinatura = só o que o {{OPERADOR}} ordena (`00-core/PROTOCOLO-MULTI-MODELO.md` §1-quinquies); rotina na nuvem = a cota dela. Teto, reserva de janela e onde o gasto é medido (`tokens/…`). Custo por execução, com a data da medição, ou *"não medido"*.

## 5. Entradas e saídas
Tabela **o que lê** (arquivo, fila, API, mensagem; com o formato) e **o que grava** (arquivo, fila, mensagem enviada, registro). O contrato mínimo de cada uma: campos obrigatórios, quem escreve, quem lê depois. Onde fica o rastro (`CLAUDE.md` §11: o que só existe na conversa não existe).

## 6. Decisões e réguas
**O que trava** (o agente para e registra) e **o que reprova** (o resultado é recusado). Cada régua com o mecanismo que a aplica (função, hook, `verificar-propagacao.py`) ou a marca *regra sem mecanismo*. Aqui moram os pisos, os tetos e os critérios numéricos, ou o ponteiro para `POLITICAS-DE-DECISAO.md` quando o número é de lá.

## 7. Alçada
Quais itens da lista fechada o agente toca (1 dinheiro · 2 contrato · 3 mensagem a terceiro e publicação · 4 apagar de vez · 5 infraestrutura compartilhada · 6 componente externo · 7 divergir de regra) e como cada um é segurado: aprovação onde o {{OPERADOR}} está, `EXCECOES` do `autonomia.py` (cita-se a linha), ou *"não toca"*. **Confere-se com `python3 40-operacao-rotinas/ferramentas/autonomia.py --ato "<ato>"`** e o resultado entra aqui. O que for exceção declarada tem a palavra literal do {{OPERADOR}} e a data.

## 8. Como se testa
Os comandos exatos, na ordem, com o resultado esperado: teste unitário, simulação, ensaio com dado sintético, leitura das primeiras execuções reais. O que cada teste prova e o que **não** prova. Qual teste precisa rodar antes de ligar e qual depois de cada mudança. Teste que não existe se lista aqui como lacuna.

## 9. Replicar
> Quando o {{OPERADOR}} pede para subir o agente para um cliente ou fazer um igual para outra frente nossa, é esta seção que se abre.

**9.1 O que é da casa e o que é da conta.** Tabela de duas colunas. **Da casa (vai junto, igual em toda réplica):** o mecanismo, o código, a régua, o molde da task, o contrato das entradas e saídas. **Da conta (se escreve de novo em cada réplica):** o fato, a voz, os números, as pessoas, os grupos, as chaves, o horário, o limite. Cada linha com o arquivo onde mora.

**9.2 Passo a passo.** Numerado; cada passo diz quem faz (sessão, varredor, {{OPERADOR}}), o arquivo que cria ou muda, e o **veto** que o reprova. Dois destinos, quando valerem os dois: **(a) outra frente nossa** (copia-se o molde de task, a configuração e o registro, e o método continua sendo este) e **(b) a conta de um cliente** (o cliente recebe mecanismo e resultado: o repositório dele leva o molde de `90-templates/repo-cliente/` e as ferramentas que a §11.6 já propaga; **o `100-métodos/` nunca vai a cliente**, `CLAUDE.md` §11.7).

**9.3 Testes que provam que subiu.** Comandos com a saída esperada, idênticos aos da seção 8 quando servem, mais o teste de que **a réplica não lê nem grava dado de outra conta**. Réplica sem esses testes em ✅ não está no ar.

**9.4 O que nunca vai junto.** Dado de conta (nome, número, grupo, valor, arquivo, fala), chave e token, estado de execução (filas, logs, contadores), decisão do {{OPERADOR}} sobre outra conta, e o próprio `100-métodos/` para cliente. Lista explícita do que este agente em particular carrega e **não pode** passar adiante.

**9.5 O que se aprendeu replicando.** Uma linha por réplica já feita (data, destino, o que quebrou, o que mudou aqui). Vazio é escrito *"nenhuma réplica ainda"*.

## 10. Registro de iterações
Uma linha por mudança relevante, **da mais antiga para a mais nova**, reconstruída do `STATUS.md` (por `grep`), dos logs e dos planos datados. Nada de memória: sem fonte apontável, a linha não entra.

| Data | O que motivou (fala literal do {{OPERADOR}} ou o fato) | O que mudou | O descartado e por quê | O teste que provou |
|---|---|---|---|---|
| AAAA-MM-DD | *"…"* (canal, hora) ou o fato com o caminho | arquivo e comportamento | alternativa recusada + razão | comando ou leitura |

**Regra de manutenção:** toda iteração nova entra aqui **no mesmo ato** em que muda o código ou a configuração; iteração sem linha é a mesma falha de "método criado e não roteado". O que o {{OPERADOR}} disser que vira regra sobe para a seção 6; o que só marcou a história fica aqui.

## 11. Divergências abertas e lacunas
Tabela: **o que diverge** (dois caminhos:linha) · **visto em** (data) · **o que foi feito** (corrigido, ou aberto com o dono). Lacuna conhecida (teste ausente, medição ausente, código citado que não existe) entra aqui, não se esconde.

## 12. 🔴 Veto (régua do gate)
Lista curta, no formato da tabela do `100-métodos/METODO-GATE-DE-CONGRUENCIA.md` §3: o que reprova sozinho neste agente. **É esta lista que vai, resumida, para a tabela do gate.**

---
*Instituído em AAAA-MM-DD. Fontes: <caminhos>. Última leitura do estado real: AAAA-MM-DD.*
