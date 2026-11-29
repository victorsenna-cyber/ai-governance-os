# pdf-bpmn/ — MODELO 13 do catálogo de PDF: **BPMN** (mapa da operação em raias)

> Nasceu do mapa BPMN da operação de uma conta, aprovado pelo {{OPERADOR}} e promovido a modelo (alçada {{OPERADOR}}): o gerador, os diagramas e os marcadores de lá viraram aqui um motor genérico que lê um JSON. **Amostra:** `exemplo/MODELO-13-BPMN.pdf`, conta fictícia.

## O que é

Documento de **ESTRUTURA** (`pdf-noturno/README.md` §3-bis) que mostra **como a operação de uma conta funciona hoje**, em BPMN de raias horizontais (uma raia por papel), e **os pontos numerados em que o sistema entra**, cada um com a forma e a cor do seu estado. Texto no modelo 3 (elétrico claro A4, paleta `marinho`); os mapas em página deitada (`.paisagem` do `eletrico.css`).

A ordem que funcionou no primeiro uso, e que a amostra repete:

1. **capa** · 2. **o mapa inteiro em uma linha** (etapas agrupadas por mapa + a linha de apoio, com os pontos) e **a legenda** (eventos, tarefa cheia × tracejada, decisão, seta cheia × tracejada, os cinco estados) e a tabela das raias · 3. **um mapa por página deitada**, com a faixa dos pontos daquele mapa embaixo · 4. **onde a operação conversa** (opcional) · 5. **os pontos de cada mapa** em tabela: onde · estado · como · pra quê · por quê · 6. **os gargalos**, contados do desenho, e **a ordem** · 7. **o que falta** (seu × nosso) e **o que o mapa não faz**.

**Quando usar:** a conta precisa ver a própria operação antes de ver o que muda; mapa de processo de cliente; "onde o sistema entra e por quê". A caixa mostra a operação **como ela é**; o sistema entra como **marcador sobre a caixa**, nunca como raia.

**A régua que faz o gargalo aparecer:** caixa **tracejada** = a informação da etapa fica na conversa, no papel ou na cabeça. Seta **tracejada** = passa por mensagem. O gerador conta e põe no texto.

## Como se gera

Escreve-se o `mapa.json` na pasta do entregável (`clientes/<Conta>/entregaveis/<AAAA-MM-DD - mapa bpmn>/`) e roda-se:

    python3 -X utf8 "<repositório>/90-templates/pdf-bpmn/gerar_bpmn.py" "<pasta>/mapa.json" --png "<pasta>/png"

Saem na pasta do JSON: o HTML (gerado, **não se edita**), o PDF (pelo `pdf-noturno/gerar_pdf.py`, que reprova Type3, fita cortada e página em branco), as cópias de `noturno.css`, `eletrico.css`, `eletrico-claro.css` e `fontes/`. `--so-html` para só o HTML; `--png <pasta>` grava cada página para conferir a olho.

**Antes de imprimir, cada diagrama passa pela conferência do motor** (`bpmn_raias.Diagrama.conferir`): texto medido com a própria fonte, nenhuma linha passa da caixa, nenhuma seta atravessa caixa, nenhuma caixa encosta em outra ou sai da raia, nenhum rótulo encosta, nenhum marcador cobre título, todo caractere existe na fonte. **Erro = não gera**; a mensagem diz o nó. Cruzamento de setas só é informado.

| Arquivo | O que é |
|---|---|
| `gerar_bpmn.py` | lê o JSON, monta o HTML (capa, mapa em uma linha, legenda, faixas, tabelas, blocos de texto) e imprime |
| `bpmn_raias.py` | o motor do desenho: raias, tarefa, decisão, eventos, setas, marcador por estado, conferência. **Defeito de desenho se corrige aqui** |
| `exemplo/mapa.json` | a amostra completa, conta fictícia: parte-se dela |
| `exemplo/MODELO-13-BPMN.pdf` | a amostra impressa (11 páginas, aprovada no `gerar_pdf.py`) |

CSS próprio não existe: as folhas são as do `pdf-noturno/`; o pouco que as tabelas dos pontos pedem mora no `ESTILO` do gerador. A paleta do texto é `html[data-paleta="marinho"]` do `eletrico-claro.css`; a do desenho, `P` e `SINAL` do `bpmn_raias.py` (as duas se trocam juntas).

## O formato do `mapa.json`

Campos de texto aceitam HTML curto (`<strong>`, `<em>`, `<br>`, `<span>`); os textos dentro do desenho são escapados. Em qualquer texto, `{tarefas}`, `{tracejadas}`, `{dono}`, `{pontos}` e `{estado_em}` viram o número contado.

**Topo:** `titulo` · `saida` (nome do PDF) · `html` · `paleta` (padrão `marinho`; as demais do `eletrico-claro.css` valem) · `css_extra` (lista de folhas **da própria pasta do JSON**, ligadas por último; é por onde entra a camada de uma conta, como uma folha de letra maior) · `estado_em` (a data do estado dos pontos, `"DD/MM"`) · `legenda_sistema` (título da 3ª coluna da legenda) · `pontos_colunas` (os quatro títulos da tabela dos pontos; padrão *Onde · estado*, *Como o sistema entra*, *Pra quê*, *Por quê*) · `contagem`: `fora` (raias que não contam como tarefa: o ERP), `dono_raia`, `dono_prefixo` (subtítulo que começa com ele conta como tarefa do dono) · `capa`: `kicker` (lista de partes, que saem espaçadas, ou texto pronto), `titulo` (HTML, com `<span>` no destaque), `lead`, `botao`, `rodape`.

**`diagramas`**, um por mapa: `id` (`"A"`), `prefixo` (letra única por diagrama, para o CSS do SVG), `largura` (1360 = página deitada), `caixa` (largura padrão da tarefa), `raias`: `[id, nome (com \n para quebrar), altura]`.
- `nos`: `tipo` `tarefa` (padrão: `x` = borda esquerda, `titulo`, `sub` com `\n`, `w`, `tracejada`, `dy`) · `decisao` (`x` = centro, `rotulo`, `rot_lado`) · `inicio` · `fim` · `elo` (continua em outro mapa) · `tempo` (hora marcada), com `x` = centro, `rotulo`, `rot_lado` (`t b l r tl tr bl br`).
- `setas`: `de`, `para`, `saida` e `entrada` (`r l t b`), `msg` (tracejada), `rot`, `rot_xy`, `via` (lista de pontos). Coordenada é número **ou referência a um nó já declarado**: `"fec.cx+5"`, `"nota.cy"` (campos `x y cx cy w h dir base`). Sem `via`, a rota é automática em L ou Z.

**`pontos`**, um por marcador: `n`, `mapa`, `no` (o nó em que o selo pousa, canto superior direito; `canto` muda), `estado` (`ar` · `montando` · `planejado` · `fora` · `combinar`), `onde`, `nome` (curto, para a faixa sob o mapa), `como`, `pra_que`, `porque`, `detalhe` (o estado por extenso). **Estado é fato datado:** mudou, muda-se no JSON e regenera-se. Cada `porque` com fala leva a fonte: *"…"* (pessoa, data).

**`paginas`**, na ordem, numeradas sozinhas (`01 · rótulo`): `tipo` `texto` · `mapa` (`diagrama`) · `pontos` (`mapa`), com `rotulo`, `titulo`, `destaque`, `sub` e `blocos`. Blocos: `{"h2"}` · `{"p"}` · `{"nota"}` · `{"destaque": {lead, texto}}` · `{"tabela": {colunas: [[nome, largura]], linhas, classe}}` · `{"passos": [{titulo, quando, texto}]}` · `{"numeros": [[número, legenda]]}` (três colunas de número grande) · `{"macro": {linha: [{titulo, etapas: [[l1, l2, [pontos]]]}], apoio: {titulo, itens: [[nome, [pontos]]]}, nota}}` · `{"legenda": true}`.

## Regras do primeiro uso que viram regra do modelo

- **Fonte de cada caixa e de cada ponto** num `LEIA-ME.md` ao lado do PDF (caminho:linha); o que não tem fonte fica de fora e é dito pelo nome em "o que o mapa não faz"; o que foi inferido vai como hipótese no LEIA-ME.
- **Estados lidos assim:** *no ar* = funciona hoje com dado real · *montando* = a peça existe e ainda não roda com o dado da conta · *planejado* = tem lugar e fase, nada construído · *fora do contrato* = à parte · *a combinar* = pedido novo sem escopo. Tela no ar **sem dado** é "montando".
- Sem projeção de dinheiro (documento de estrutura). Nada confidencial das destilações, nenhum salário, nenhuma fala de terceiro sobre o dono.
- **Exceção, quando o pedido é a estimativa** (o recorte 80/20 do mapa, com o dinheiro de cada ponto): um mapa só, poucos pontos, e a conta em três cenários com o bloco `numeros` e tabelas. Aí vale a régua da ancoragem: todo número com fonte ou marcado como hipótese, `n=0` escrito onde não há medição, dinheiro gerado separado do poupado, margem aplicada antes de somar, conservador aceitável, e a conta reproduzível num `contas.py` ao lado do JSON. Página de `tipo: pontos` aceita `blocos` depois da tabela. Destaque, nota e números não quebram entre páginas.
- Fala do dono entra literal, com a data; "você" é o dono.

## Veto

Diagrama reprovado na conferência, PDF reprovado no `gerar_pdf.py` ou HTML editado à mão: **não se entrega**. Parte-se do `exemplo/mapa.json`, nunca do HTML do último cliente.
