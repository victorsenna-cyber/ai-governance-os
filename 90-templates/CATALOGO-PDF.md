# CATÁLOGO DE MODELOS DE PDF · o número que o operador manda

> **Os modelos são numerados para que o pedido seja um número.** **O pedido vem como "PDF modelo 3"; este arquivo diz o que é, e nada mais se pergunta.** Sem número no pedido, vale o **modelo 1**. Cada modelo aponta para a pasta que o gera; a regra de cada um mora lá, não aqui.

## Os modelos

| Nº | Nome | Como é | Quando | Gerador e carga |
|---|---|---|---|---|
| **1** | **Elétrico A4** ⭐ padrão | fundo preto-azulado, azul elétrico, Anton caixa alta; A4. **Sem as listras do topo da capa** (vale também para o 2) | documento de conta, plano, estrutura, proposta que se lê para **entender** | `pdf-noturno/`: `noturno.css` → `eletrico.css` · `gerar_pdf.py` |
| **2** | **Elétrico celular** | o mesmo, em página 90 × 160 mm, para ler no telefone | quem recebe só tem o celular (roteiros, stories, listas) | `noturno.css` → `noturno-celular.css` → `eletrico.css` |
| **3** | **Elétrico claro A4** | mesmas fontes e classes, fundo claro, **cor da conta** no lugar do azul, **capa sem fita** | conta com paleta própria, leitura no PC | `noturno.css` → `eletrico.css` → `eletrico-claro.css`, com `html[data-paleta="<conta>"]` (paleta nova entra na folha, nomeada) |
| **4** | **Elétrico claro celular** | o 3 em página de celular | idem, no telefone | `noturno.css` → `noturno-celular.css` → `eletrico.css` → `eletrico-claro.css` |
| **5** | **Pacote de colagem** | capa limpa → o quê × quando → campos na ordem da tela, um bloco `.copiar` por campo → mensagens prontas → um post por página | quando o leitor vai **colar** texto em algum lugar (perfil, bio, mensagens, posts); nenhuma decisão para ele | `pdf-noturno/modelo-colagem-claro.html` (claro, A4); o mesmo pacote no escuro usa o 1 com `.copiar` |
| **6** | **Noturno puro** | fundo `#1e1e20`, destaque laranja `#e9a183`, sem fita | **só com pedido do operador** | `noturno.css` só |
| **7** | **Continuum formal** | fundo claro, Markdown → PDF sem mudar uma vírgula, capa por JSON | documento que se lê para **assinar**: proposta final, contrato, material formal. ⚠️ marcado para revisão | `pdf-continuum/build-pdf.py --in doc.md --capa capa.json` |
| **8** | **Dashboard de tráfego** | uma página, visual do painel de resultado, números de campanha | resultado fechado de campanha para o cliente | `pdf-dashboard-trafego/gerar_dashboard.py` com o JSON do cliente |
| **10** | **Roteiro do dia** | modelo cinza (elétrico A4, cinza, sem fita): capa → **o dia em BPMN vertical**, raia "Você" × raia "A casa" (tarefa, hora marcada de borda branca, decisão em losango, evento de tempo da casa com aviso tracejado) → o laço de cada envio → tabelas do que é seu, com o caminho de cada arquivo → checklist de fechamento | o dia do operador, a pedido (*"PDF roteiro para o meu dia"*); refaz-se no mesmo dia quando o horário muda · 🔴 **padrão de todo pedido de rotina ou de agenda do operador, mesmo sem número**; vários dias num JSON só | `roteiro-do-dia/gerar_roteiro.py roteiro.json` (o JSON é a fonte; o HTML é gerado, não se edita) |
| **11** | **Folha de call** (painel ao vivo) | modelo cinza (elétrico A4 cinza, sem fita, sem capa), **2 páginas, 3 quando a call vende produto** (a página do produto: o que é, escopo, o que lê, o que produz, o que não inclui): a 1 é o painel (objetivo numa linha em Anton grande, passos numerados com palavras-chave e **a frase exata entre aspas**, o passo obrigatório destacado com selo, opções e preço lado a lado, "Não dizer" em etiquetas); a 2 é consulta rápida (se perguntar → resposta em uma linha, demais perguntas, apontamentos, próximo passo por desfecho). Sem parágrafo nem porquê longo | **toda call do operador**; ele bate o olho e sabe o que dizer | `pdf-noturno/modelo-folha-de-call.html` → copia com `noturno.css`, `eletrico.css` e `fontes/` para a pasta da call · `gerar_pdf.py` |
| **12** | **Análise de call** (devolutiva ao cliente) | modelo 3 (elétrico claro A4, **paleta da conta**, capa sem fita), 6 páginas: capa → 01 as falas dele que decidem (literal, horário da gravação, "o que isso nos diz") → 02 o que a gente leu (diagrama da escada ou do funil como está hoje, cores da paleta, + tabela de estado: de pé, decidido, em aberto, onde a venda se perde) → 03 o que o mercado mostra (benchmark com o limite declarado; cuidados de anúncio quando o nicho pede) → 04 decisões que recomendamos, cada uma com o porquê → 05 o que falta (n=0 como n=0, de quem é) + a ponte para o produto seguinte, sem preço | o cliente pergunta *"você montou alguma análise do que eu trouxe?"*; apresenta-se em tela na call seguinte e o operador envia | `pdf-noturno/modelo-analise-de-call.html` → copia com `noturno.css`, `eletrico.css`, `eletrico-claro.css` e `fontes/` para `clientes/<Conta>/entregaveis/<data - analise da call DD-MM>/` · fonte: a `DESTILACAO-CALL-<data>.md` da conta · `gerar_pdf.py` |
| **13** | **BPMN** (modelo BPMN: mapa da operação em raias) | modelo 3 no texto (elétrico claro, paleta `marinho`, `grafite` ou `preto`: fundo preto, branco desenha, sinais na tinta; capa sem fita), **todas as páginas em A4 deitado**: BPMN em **raias horizontais por papel** (tarefa cheia × **tracejada** = a informação fica na conversa, decisão em losango, início, fim, elo e hora marcada), com os **pontos numerados em que o sistema entra**, forma e cor pelo estado (no ar · montando · planejado · fora do contrato · a combinar). Capa → o mapa inteiro em uma linha + legenda + raias → um mapa por página deitada → onde a operação conversa → os pontos de cada mapa (onde · como · pra quê · por quê) → gargalos contados do desenho e a ordem → **antes × depois em tela de sistema** (opcional: duas janelas de aplicativo desenhadas pelo motor, o dono no meio × o sistema rodando sozinho; ou uma tela na largura da página) → o que falta e o que o mapa não faz. **Modo leitor (`"modo": "leitor"`), para quem não lê BPMN (dono, prospect):** hoje e depois no mesmo desenho, as mesmas raias duas vezes (grupo `HOJE` em cima, `COM A IA · hipótese` embaixo), no máximo duas raias por cena (gente com caixa cheia, a máquina com caixa de contorno), segunda linha da caixa só para quem ou quando, a diferença no título contada do desenho, sem losango, relógio, tracejado, selo por estado nem página "como ler"; o motor recusa o que foge disso. O modo completo segue para leitor técnico e trabalho interno | mapa de processo de uma conta: como a operação funciona hoje e onde o sistema entra, antes de mostrar o que muda; AS-IS × TO-BE com a ilustração do antes (o dono no meio do processo, tomando tempo do time e dele mesmo) e do depois (a ferramenta rodando direto) | `pdf-bpmn/gerar_bpmn.py <pasta>/mapa.json` (o JSON é a fonte; os motores `bpmn_raias.py` e `tela_sistema.py` conferem desenho e tela antes de imprimir; sai pelo `gerar_pdf.py`) · parte-se do `pdf-bpmn/exemplo/mapa.json` |
| **14** | **Contrato** | papel branco, tinta e um ponto de laranja; **o C de linhas escritas do kit no fundo de toda página** (128 mm, 9% de tinta); a assinatura do kit no topo de toda página; rodapé com a identificação curta e **Página X de Y**; sem capa; cláusula numerada com o número pendurado à esquerda; campo em aberto `[assim]` marcado em laranja e **MINUTA no rodapé enquanto houver um**; bloco de assinaturas desenhado, que não se parte entre páginas. **Topo e fim: variante B, Fita a 30 graus, é o padrão** (faixa de tinta com a marca em branco, cortada no ângulo do laço); **A, Linhas escritas, e C, Fio e cursor, ficam como alternativas** (`--variante a` ou `c`). 🟡 provisório até o primeiro contrato assinado sair por ele | **todo contrato, termo e aditivo que sai da casa para assinatura**: o `.md` de `80-juridico/contratos/` preenchido ou o contrato da conta. O texto entra sem mudar uma vírgula, e o gerador confere isso caractere a caractere | `pdf-contrato/gerar_contrato.py contrato.md saida.pdf --id "..."` (minuta) · **para assinar: `--exigir-completo`**, que reprova campo em aberto · para o nosso advogado: `--interno`, que mantém nota interna e pontos de revisão · desenho em `pdf-contrato/ornamentos.py` (lê o kit da marca), regra em `pdf-contrato/README.md` |
| **9** | **Prancha de escolha** | opções visuais lado a lado, para o cliente escolher uma | degrau 5 do desenho de produto, kit de marca, direção de arte | `prancha-de-escolha/gerar_prancha.py` (`METODO-PRANCHA-DE-ESCOLHA.md`) |

## A classe vem junto, quando fizer diferença

O número escolhe a **cara**. A **classe** escolhe o que o documento faz (`pdf-noturno/README.md` §3-bis), e se decide pelo momento do leitor, não pelo pedido:

| Letra | Classe | Pergunta do leitor | Eixo |
|---|---|---|---|
| **E** | ESTRUTURA | "como isso funciona?" | o mecanismo, diagrama, peça por peça |
| **D** | DECISÃO | "por que eu faria isso?" | a economia: custo da inação, cenários, payback |
| **F** | FORMAL | "eu assino?" | escopo, preço, condições, prazo (modelo 7) |
| **C** | COLAGEM | "o que eu colo, onde, quando?" | campos e mensagens prontas (modelo 5) |

Pedido "PDF 1-D" = elétrico A4, classe decisão. Sem letra, a classe segue a régua do §3-bis (quem não visualiza recebe ESTRUTURA).

## O que vale para todos

- **Todo PDF do noturno (1 a 6) sai pelo `pdf-noturno/gerar_pdf.py`**, que reprova Type3, fita cortada e página em branco. Reprovado não se entrega.
- **Documento de cliente mora em `clientes/<Conta>/entregaveis/<AAAA-MM-DD - nome>/`**, HTML e PDF juntos, linha no `entregaveis/README.md`.
- **Parte-se do modelo da pasta, nunca do HTML do último cliente.** CSS novo por documento não existe; defeito se corrige no modelo.
- **Folha para o operador** (roteiro de call, interno): **modelo 11, folha de call**, feita para uso ao vivo. A folha longa, em páginas de tabela, é o que não se faz mais.
- 🔴 **Tudo o que é para o operador ler sai também em PDF, no modelo cinza:** modelo 1 (elétrico A4) em preto e cinza, sem fitas, com o bloco `<style>` de cinza (`--azul:#8F8F8F`, `--azul-claro:#C4C4C4`, fundo `#0A0A0A`, `.capa .botao` claro) que mora no exemplo de uma análise anterior da própria conta. Vale para pauta de call, preparação e documento interno; o pedido não precisa vir.

## A amostra visual de cada modelo

Um PDF por modelo, conta fictícia "Oficina Alvorada", rótulo "MODELO N · amostra" na capa, fonte ao lado:

| Nº | PDF |
|---|---|
| 1 | `pdf-noturno/exemplos/MODELO-1-ELETRICO-A4.pdf` |
| 2 | `pdf-noturno/exemplos/MODELO-2-ELETRICO-CELULAR.pdf` |
| 3 | `pdf-noturno/exemplos/MODELO-3-ELETRICO-CLARO-A4.pdf` (paleta `papel-musgo`) |
| 4 | `pdf-noturno/exemplos/MODELO-4-ELETRICO-CLARO-CELULAR.pdf` (paleta padrão) |
| 5 | `pdf-noturno/exemplos/MODELO-5-PACOTE-COLAGEM.pdf` |
| 6 | `pdf-noturno/exemplos/MODELO-6-NOTURNO-PURO.pdf` |
| 7 | `pdf-continuum/exemplo/MODELO-7-CONTINUUM-FORMAL.pdf` (⚠️ o `build-pdf.py` exige WeasyPrint; sem ele, sai pelo Chrome sem interface, com a capa dentro da área útil) |
| 8 | `pdf-dashboard-trafego/exemplo/MODELO-8-DASHBOARD-TRAFEGO.pdf` |
| 10 | `90-templates/roteiro-do-dia/` (o JSON é a fonte; o HTML é gerado) |
| 11 | `pdf-noturno/modelo-folha-de-call.html` (o modelo vazio, com as regras no comentário do topo) |
| 12 | `pdf-noturno/modelo-analise-de-call.html` (o modelo vazio, com as regras no comentário do topo) |
| 13 | `pdf-bpmn/exemplo/MODELO-13-BPMN.pdf` (conta fictícia "Oficina Alvorada", 11 p., aprovado no `gerar_pdf.py`; fonte `pdf-bpmn/exemplo/mapa.json`) · modo leitor: `pdf-bpmn/exemplo/MODELO-13-BPMN-LEITOR.pdf` (3 p.; fonte `pdf-bpmn/exemplo/mapa-leitor.json`) |
| 14 | fonte da amostra: `pdf-contrato/exemplo/AMOSTRA-CONTRATO-ASSESSORIA.md` (conta fictícia "Oficina Alvorada", texto do `TEMPLATE-CONTRATO-ASSESSORIA.md`, campos deixados em aberto de propósito para mostrar a marca de campo e o MINUTA do rodapé); o PDF gera-se dela com o kit da marca no lugar (`pdf-contrato/README.md` §8) |
| 9 | `prancha-de-escolha/exemplo/MODELO-9-PRANCHA-DE-ESCOLHA.pdf` (🔴 defeito conhecido do modelo: o `gerar_prancha.py` carrega fontes variáveis do Google, que saem como Type3 no PDF; imprimir com fontes estáticas, como no noturno) |

Exemplos antigos continuam em `pdf-noturno/exemplos/EXEMPLO-*.pdf`.

**Modelo novo entra aqui com o próximo número livre, na mesma tarefa em que nasce** (REGRA Nº 1). Número nunca se reaproveita.
