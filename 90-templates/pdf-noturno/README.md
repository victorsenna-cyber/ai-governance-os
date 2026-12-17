# PDF NOTURNO — segundo gerador de PDF do repositório

> **Origem:** casa de origem do template · **Alçada:** {{OPERADOR}}
> **Gatilho:** entregar o `.md` puro faz a formatação sair toda diferente quando aberto num bloco de notas. A visualização precisa ser preservada via PDF.
> **Convive com** `90-templates/pdf-continuum/` — não o substitui. Ver §3.
>
> 🔴 ⭐ **Ampliado, alçada {{OPERADOR}}** (o modelo de PDF virou canônico, sem eliminar o outro, com uma distinção entre eles). **O que virou canônico não é a folha de estilo — essa já era desde 18/09. É a ARQUITETURA DE CONTEÚDO do PDF de funil (exemplar da classe ESTRUTURA): mapa inteiro primeiro, cada seção detalhando uma caixa do mapa, diagrama abrindo cada seção.** Isso é uma **classe de documento**, e agora são três. **§3-bis é a parte nova deste arquivo.**

---

## 1. O QUE É

**Uma folha de estilo única, escura, que preserva no PDF a leitura que o `.md` tem renderizado.** Fundo `#1e1e20`, texto `#d8d6d3`, destaque `#e9a183`.

**A marca da casa:** toda capa carrega a assinatura horizontal do kit (`945-branding/01 - identidade visual/logo-continuum/kit-final/svg/`, uma cor: `-branco` nas folhas escuras, `-preto` na `eletrico-claro.css`), no topo, por `.capa::before` (`--marca-img`, `--marca-l`: 46 mm no A4, 30 mm no celular); o documento não escreve nada, e a folha de call (modelo 11) a leva em `.k-topo` / `.k-marca`. O bloco entre `/* >>> MARCA CONTINUUM` e `/* <<< MARCA CONTINUUM */` em `noturno.css`, `noturno-celular.css`, `eletrico.css` e `eletrico-claro.css` é **gerado**: não se edita à mão. Marca mudou no kit: `python3 -X utf8 marca.py` reescreve o bloco (o kit precisa estar na pasta acima), e regeram-se as amostras de `exemplos/`. `python3 -X utf8 marca.py --conferir` devolve código 1 se o bloco divergir do kit. Não girar, não recolorir pela paleta da conta, não redesenhar.

**Por que existe, e não é preferência estética:** o `.md` é o formato de trabalho e **só é legível dentro de um leitor que renderize**. Aberto em bloco de notas, vira texto com sinais de marcação — e quem recebe não vê nada do que foi construído. **O PDF é o que carrega a leitura para fora da casa.**

---

## 2. COMO SE USA

> 🔴 **Pedido por número:** o operador pede "PDF modelo N"; a tabela dos números está em `../CATALOGO-PDF.md` (1 elétrico A4, 2 elétrico celular, 3 elétrico claro A4, 4 elétrico claro celular, 5 pacote de colagem, 6 noturno puro, 11 folha de call, 12 análise de call; 7 a 10 e 13 são os outros geradores). Sem número, modelo 1.

```
pasta-do-documento/
  documento.html      ← cópia do modelo-estrutura.html (ou do modelo-colagem-claro.html) desta pasta, nunca do HTML de outro cliente
  noturno.css         ← cópias desta pasta, as três juntas
  eletrico.css
  fontes/             ← as fontes estáticas (Anton, Inter, Montserrat)
```

```bash
python3 90-templates/pdf-noturno/gerar_pdf.py pasta-do-documento/documento.html --png pasta-do-documento/
```

🔴 ⭐ **Todo PDF desta pasta sai pelo `gerar_pdf.py`.** Ele imprime pelo Chrome e **reprova**, com código 1, o PDF com fonte Type3, com fita da capa que não chega às duas bordas com texto, com página em branco ou com folha de estilo citada no HTML e ausente da pasta (o Chrome imprime sem ela, em silêncio, e sai letra preta em fundo preto). **Reprovado não se entrega.** Para conferir um PDF já pronto: `python3 gerar_pdf.py --conferir arquivo.pdf --html documento.html`. Depois de aprovado, olhar o PNG da capa: o script confere o que se mede, o olho confere o resto.

🔴 **Destino do documento de cliente: `clientes/<Conta>/entregaveis/<AAAA-MM-DD - nome>/`, HTML e PDF juntos, com linha no `entregaveis/README.md`.** Nunca na raiz da conta nem numa pasta de entregas solta.

**🔴 Não se escreve CSS novo por documento.** Classe nova que sirva a mais de um documento entra aqui; ajuste de um documento só não entra em lugar nenhum — **se precisou, quase sempre o conteúdo é que está errado.**

### As classes

| Classe | Para quê |
|---|---|
| `.capa` | primeira página, com `.kicker`, `h1`, `.lead`, `.rodape` |
| `.sub` | linha abaixo do título, cinza |
| `.ancora` | frase central grande, com `<span>` na cor de destaque |
| `.destaque` | bloco com barra lateral. `.lead` dentro dele é a frase-título |
| `.nota` | caixa discreta, para ressalva ou contexto |
| `.numeros` | três colunas com `.n` (número grande) e `.lbl` |
| `.fluxo` | SVG de diagrama, largura total · `.legenda-fluxo` abaixo |
| `.page-break` | quebra de página |
| `.copiar` + `.copiar-rotulo` | **bloco de texto que o leitor vai copiar**: roteiro, mensagem pronta, legenda. O rótulo acima diz onde o texto entra. Um bloco por coisa a copiar |

---

### Variante celular

`noturno-celular.css`, carregado **depois** do `noturno.css`. Troca a página A4 por **90 × 160 mm** e ajusta capa e corpo para leitura em tela de telefone. **Usar quando quem recebe só tem o celular**, que é o caso de boa parte das contas. Não muda cor, fonte nem classe.

**Primeira aplicação:** um PDF de roteiros de uma conta (classe ESTRUTURA), com a fonte em HTML ao lado.

### ⭐ Variante elétrica: o MODELO PADRÃO de PDF da casa *(regra da casa)*

`eletrico.css`, carregado **depois** do `noturno.css` (e do `noturno-celular.css`, se for celular). Fundo `#05070F`, azul `#2F6BFF → #5B8CFF`, branco puro; títulos em **Anton** caixa alta, rótulos em **Montserrat** espaçada, corpo em **Inter** (as três de `fontes/`, arquivos estáticos). Acrescenta `.rotulo`, `.passo`, `.arquivos` e `.fluxo.alto` (diagrama limitado pela altura da página).

🔴 **Sem as duas fitas do topo da capa (alçada {{OPERADOR}}).** A `.fita` fica oculta no `eletrico.css`, o miolo da capa sobe de 36,25% para 22% da página, e o `modelo-estrutura.html` e as amostras saem sem as `div.fita`. Vale para o modelo 1 (A4) e o modelo 2 (celular), que usam a mesma folha; o claro já era sem fita e segura os 36,25% dele. A versão com as fitas fica no histórico do git. O `gerar_pdf.py` só cobra fita que a folha deixa aparecer: div esquecida num HTML com a folha nova não reprova. O que se lê abaixo sobre a fita vale para quem ainda usa uma folha com fita.

🔴 **Padrão, para todo PDF que sai do gerador noturno** ({{OPERADOR}}). ~~Só para material de marca; documento de conta e de método no noturno puro~~ *(vigente por algumas horas em 16/10, revogado pela mesma alçada)*. **O noturno puro continua disponível, mas só quando o {{OPERADOR}} pedir.** Carga padrão: `noturno.css` → (`noturno-celular.css`, se celular) → `eletrico.css`.

🔴 ⭐ **A capa se mede pela página, e nada dela se sobrescreve no documento (regra da casa).** A capa elétrica foi desenhada na página de celular, com medidas fixas: fita de 140 mm, capa de 160 mm. Em A4 a fita parava no meio da página. Cada documento A4 remendava altura e posição e esquecia a largura, e o remendo viajava para o documento seguinte, que copiava o HTML do anterior: vários PDFs seguidos. O defeito voltou mais de uma vez em pouco tempo, porque o erro foi corrigido no PDF e o modelo continuou quebrado. **Hoje:**
- `noturno.css` e `noturno-celular.css` declaram o tamanho da página em `--pag-l` e `--pag-a`; a capa usa essa altura, as posições são % da capa e a fita tem 150% da largura da página, centrada. **A4 e celular saem certos sem uma linha de CSS no documento.** Quem muda o `@page size` muda as duas variáveis no mesmo ato.
- **A frase da fita vai uma vez no `data-texto`**, terminando em `" · "`; a folha a repete doze vezes e corta o que sobra. Texto dentro da `div` ainda aparece, mas não se repete.
- **As fontes são arquivos estáticos em `fontes/`, declarados no `eletrico.css`.** Nunca pelo link do Google Fonts: a fonte variável entra no PDF do Chrome como Type3 e o PDF abre quebrado (caso real).
- ⭐ **Defeito achado num PDF se corrige AQUI, no mesmo ato, e só depois no documento.** O documento é regenerado a partir do modelo corrigido.

**Página deitada** (`.paisagem`): `<div class="paisagem"> ... </div>` abre e fecha a própria página em A4 paisagem, com margem menor; o resto do documento segue em retrato. Para o diagrama que pede largura (mapa em raias, linha do tempo). Dentro dela, o SVG usa `class="fluxo"` e cabe em cerca de 273 × 160 mm abaixo do título.

**Página de prompt** (`.prompt`, 16/10): texto para o leitor colar na IA dele, em fonte de 4,4 pt de propósito, para caber numa página e ser lido como prompt, não como texto. **Sempre acompanhado do mesmo texto em `.md`**, porque texto copiado de PDF leva as quebras de linha.

⚠️ **No Chrome, o `<style>` de um SVG vale para o documento inteiro.** Dois SVGs com a mesma classe (`.bx`, `.ts`) brigam, e o último vence. **Prefixar as classes de cada SVG** (`p-bx`, `q-ts`). O WeasyPrint isola; o Chrome não.

🔴 **Acento de título no pé da página anterior (corrigido no modelo).** Título `h1`/`h2` em Anton que abre uma página (depois de `page-break` ou da capa) perdia o acento das maiúsculas: o Chrome o desenhava solto no pé da página anterior ("NAO E", "MAQUINA"). Causa: `line-height` 1.02 deixa o acento fora da caixa da linha. Conserto no `eletrico.css`: `padding-top` em `h1` e `h2`. **Documento gerado antes da correção com título acentuado no topo de página: recopiar o `eletrico.css` e regerar.** Conferência rápida: extrair o texto do PDF e procurar "NAO " ou "E " solto no pé de página.

**Primeira aplicação:** um PDF de mapa de um repositório (classe ESTRUTURA, celular).

### Variante elétrica clara

`eletrico-claro.css`, carregado **depois** do `eletrico.css`. Mesmas fontes, classes e capa; só a paleta muda para fundo claro, com a cor da conta no lugar do azul, e **a capa sai sem fita**. Paleta por conta em `html[data-paleta="..."]` (de exemplo: `papel-musgo`; `marinho`, a paleta do modelo 13, `../pdf-bpmn/`); sem atributo, papel e grafite. Paleta nova de conta entra nessa folha, nomeada, nunca no documento. Carga: `noturno.css` → `eletrico.css` → `eletrico-claro.css` (A4; para celular, `noturno-celular.css` logo depois do `noturno.css`).

⭐ **Modelo que nasceu com ela: `modelo-colagem-claro.html`, o PACOTE DE COLAGEM.** É a quarta forma de documento, ao lado das três classes do §3-bis: responde *"o que eu colo, onde, e quando?"*. Capa limpa → o que fazer (o quê × quando) e como o canal vende, numa página → os campos do perfil na ordem da tela, um `.copiar` por campo → mensagens prontas → um post por página. Nenhuma decisão para o leitor. Exemplo gerado: `exemplos/MODELO-5-PACOTE-COLAGEM.pdf`. ⚠️ No A4, quebra de página só onde o leitor muda de tarefa: a cada bloco curto, a página fica vazia.

⭐ **`modelo-folha-de-call.html`, a FOLHA DE CALL, modelo 11.** Painel ao vivo para o operador: página 1 com o objetivo numa linha, os passos com a frase exata entre aspas, o passo obrigatório destacado, as opções com preço e o "Não dizer"; página 2 de consulta rápida. As regras estão no comentário do topo do modelo.

⭐ **`modelo-analise-de-call.html`, a ANÁLISE DE CALL, modelo 12.** Devolutiva ao cliente sobre uma conversa nossa, no claro com a paleta da conta: as falas dele que decidem, o que a gente leu (diagrama com as cores da paleta, por `var(--azul)` e afins dentro do SVG), o mercado, as decisões recomendadas e o que falta. Regras no comentário do topo.

⭐ **O MODELO BPMN, modelo 13, mora em `../pdf-bpmn/`.** Usa estas folhas (`eletrico-claro.css` com `data-paleta="marinho"` e a `.paisagem` do `eletrico.css`) e este `gerar_pdf.py`; o desenho em raias e a conferência dele são do `pdf-bpmn/bpmn_raias.py`. Fonte do documento: um `mapa.json`.

### Gerar no Windows, sem WeasyPrint *(pelo `gerar_pdf.py`)*

No Windows, o WeasyPrint costuma não carregar. O `gerar_pdf.py` usa o Chrome sem interface, que gera o mesmo resultado, incluindo o fundo da página e o rodapé numerado, e imprime num caminho temporário sem acento, porque o Chrome falha com caminho acentuado vindo do Git Bash. Precisa de PyMuPDF (`python3 -m pip install pymupdf`). ⚠️ **Texto copiado de PDF leva as quebras de linha da página.** Se o leitor vai colar o texto em outro aplicativo, mandar também o texto puro pela conversa.

## 3. 🔴 QUAL DOS DOIS USAR

| | `pdf-continuum/` | **`pdf-noturno/`** |
|---|---|---|
| **Fundo** | claro | **escuro** |
| **Entrada** | Markdown + capa JSON | **HTML** |
| **Serve a** | proposta, contrato, material formal | **documento de método, plano, estrutura, diagrama** |
| **Origem** | derivado de um PDF de destilação de call | esta folha |

> ⭐ **A régua: documento que se lê para ENTENDER vai no noturno. Documento que se lê para ASSINAR vai no continuum.**
>
> ⚠️ **O `pdf-continuum` está marcado para revisão** ({{OPERADOR}}) — ele é derivado de um PDF de conta específica e nunca foi reescrito como template de casa.

---

## 3-bis. 🔴 ⭐ AS TRÊS CLASSES DE DOCUMENTO

> **Regra da casa.** A §3 escolhe o **gerador**. Esta escolhe **o que o documento faz** — e é a decisão que vem primeiro, porque duas das três classes rodam no mesmo gerador e saem completamente diferentes.

### A régua, em uma pergunta

> ## 🔴 Que pergunta do leitor este documento responde?

| Pergunta do leitor | Classe | Gerador | O eixo do documento |
|---|---|---|---|
| ***"como isso funciona?"*** | **ESTRUTURA** | noturno | **o mecanismo** — diagrama, peça por peça |
| ***"por que eu faria isso?"*** | **DECISÃO** | noturno | **a economia** — custo da inação, cenários, payback |
| ***"eu assino?"*** | **FORMAL** | continuum | **o compromisso** — escopo, preço, condições, prazo |

🔴 **As três são legítimas e nenhuma substitui outra.** O erro nunca é a classe existir; é **usar a classe errada para o momento errado do interlocutor.**

### ⭐ A ordem entre ESTRUTURA e DECISÃO, e ela não é intuitiva

> ## Quem ainda não VÊ o que está sendo proposto não tem como avaliar se vale a pena.
>
> **Economia apresentada a quem não visualiza o mecanismo não convence — convida a conferir a conta.** O leitor procura o ponto discutível do número porque é a única parte que ele consegue examinar, e **passa a discutir a projeção em vez de entender o método.**

**Com `n=0`, isso é pior ainda:** a projeção é, por construção, hipótese — e hipótese no eixo de um documento é o lugar mais frágil que ela podia ocupar.

| Estado do leitor | O que entregar |
|---|---|
| **não visualiza o que é** | **ESTRUTURA primeiro.** Decisão depois, e aí ela é curta |
| **já visualiza, falta razão para mover** | **DECISÃO direto** |
| **já decidiu, falta assinar** | **FORMAL** |

🔴 **Isso não autoriza entregar as três.** Três documentos sobre a mesma coisa é falha de absorção (`METODO-ESTIMATIVA-DE-CARGA.md` §3), não diligência. **Escolhe-se uma.**

### A arquitetura do documento de ESTRUTURA

**É o que ficou canônico em 19/09, e a sequência é a regra:**

| # | Página | O que faz |
|---|---|---|
| **1** | capa | título, uma linha do que o documento mostra |
| **2** | 🔴 **o mapa inteiro, como um diagrama só** | *"tudo que vem depois é o detalhe de uma destas caixas"* |
| **3+** | **uma seção por peça do mapa** | cada uma **abre com o próprio diagrama**, e detalha um nó |
| **n−1** | o que ainda precisa existir | **nosso × seu**, explícito |
| **n** | ⭐ **o que este documento NÃO faz** | o que só se sabe depois — **declarado, não omitido** |

> ⭐ **Por que o mapa na página 2 muda a leitura inteira:** ele dá ao leitor o modelo mental **antes** do primeiro parágrafo. Toda seção seguinte tem um lugar onde encaixar, e **o leitor nunca fica perdendo posição** — é a régua do §2 do `METODO-CAMADA-DE-VER.md` (*"o diagrama abre"*) aplicada ao documento inteiro, e não a uma seção.

> 🔴 ⭐ **E a última página é a que mais protege.** Declarar o que ainda não se sabe — CPA, conversão, taxa de upsell — **tira do documento a promessa que ele não pode sustentar, antes que o leitor a encontre sozinho.** Documento que só afirma parece forte e é frágil; documento que nomeia o próprio limite é o contrário.

### Modos de falha desta classe

| Falha | Como se reconhece |
|---|---|
| **vira DECISÃO disfarçada** | apareceu projeção, ROI ou "quanto isso gera" no meio do mecanismo |
| **mapa que não é mapa** | a página 2 tem uma caixa que nenhuma seção seguinte detalha, ou uma seção sem caixa |
| **diagrama decorativo por seção** | o diagrama repete o que o parágrafo abaixo já disse (modo de falha 1 do `METODO-CAMADA-DE-VER.md` §5) |
| **fecha vendendo** | a última página empolga em vez de declarar limite |
| 🔴 **síntese órfã** | o `.destaque` que fecha o raciocínio caiu sozinho na página seguinte, longe dos dados que ele resume — e frases como *"os blocos acima"* passam a apontar para o nada. **Correção: uma tabela por página, com a síntese na mesma página da última** *(encontrado na segunda versão de um funil)* |

### ⭐ Quando o documento compara DUAS coisas

**É o caso mais frequente depois do mapa simples** — dois funis, antes × depois, nosso × seu. **A tentação é pôr as duas tabelas na mesma página para facilitar a comparação, e isso quase sempre estoura a página e órfã a síntese.**

> **O padrão que funciona: uma tabela por página, cada uma com os seus números grandes logo abaixo, e a síntese aritmética na mesma página da segunda.** O leitor compara pela memória dos números grandes, não pela adjacência física — e os números grandes existem justamente para serem lembrados.

---

## 4. RESTRIÇÕES

- 🔴 **Sem emoji.** As fontes do ambiente não têm os glifos, e eles saem como caixa vazia. **Em documento que sai da casa, emoji não entra de qualquer forma.**
- **Diagrama é SVG inline**, não Mermaid — o renderizador não executa JavaScript. **O Mermaid continua sendo a fonte no `.md`** (`METODO-CAMADA-DE-VER.md` §4); o SVG é a tradução para impressão.
- 🔴 **A folha de estilo do SVG vai DENTRO de cada `<svg>`, não no `<head>`.** O WeasyPrint renderiza SVG com um motor próprio que não enxerga o CSS do documento: `fill`, `stroke` e `text-anchor` declarados no `<head>` são descartados com o aviso `unknown property`, e o diagrama sai **com todas as caixas pretas e o texto desalinhado**. Um `<style>` como primeiro filho do `<svg>` resolve. **Repetir o bloco em cada `<svg>` do documento é o custo correto** — é a única exceção à regra de não escrever CSS por documento, porque não é CSS do documento, é do desenho. *(Descoberto na entrega de um funil.)*
- **Fontes disponíveis:** `Lato` (corpo), `TeX Gyre Pagella` (títulos), `Poppins`, `Carlito`, `DejaVu`. **Na linha elétrica:** Anton, Inter e Montserrat, de `fontes/`; "Lato" aponta para a Inter.
- **Margens e tipografia não se alteram por documento.** Se o conteúdo não cabe, corta-se o conteúdo.

---

## 5. APLICAÇÕES — e as duas primeiras são os dois exemplares das duas classes

| Ordem | Peça | Classe | Fonte |
|---|---|---|---|
| 1ª | PDF de método entregue a uma conta | **DECISÃO** — exemplar | HTML do método, ao lado do PDF |
| **2ª** | **PDF de funil entregue a uma conta** | ⭐ **ESTRUTURA** — exemplar | HTML do funil, ao lado do PDF |
| 3ª | PDF de encaixe entregue a uma conta | **ESTRUTURA** — variante *encaixe*: onde o que o cliente já está criando entra na estrutura. ⭐ **Página nova no padrão: "por que encaixar numa forma que já existe"** — o padrão repetido nas referências escaladas, **sem nome de concorrente**. Lição de montagem: seção curta que sobra sozinha na página sobe para a página do mapa (modo de falha "síntese órfã") | HTML do encaixe, ao lado do PDF |

| 4ª | PDF de mapa de um repositório (celular + elétrica) | ⭐ **ESTRUTURA — exemplar da linha elétrica.** Mapa na p. 2, uma seção por caixa, página de prompt para a IA do leitor (fonte mínima), última página com o limite e o próximo passo | HTML do mapa, ao lado do PDF |

> 🔴 ⭐ **A segunda NÃO substitui a primeira** ({{OPERADOR}}: não eliminar o outro, mas fazer uma distinção). **São classes diferentes, não versões.** A primeira abre pela projeção porque responde *"por que fazer isso"*; a segunda abre pelo diagrama porque responde *"como isso funciona"*. **Cada uma é o exemplar de referência da sua classe** — quem for escrever uma das duas, copia a que corresponde.
>
> **O que a sequência das duas ensinou:** a primeira não estava errada como documento de decisão. **Estava errada como primeira peça para quem tinha acabado de dizer que ainda não conseguia visualizar.** O defeito foi de ordem, não de conteúdo — e é isso que a §3-bis existe para não repetir.

### Modelo de partida

`90-templates/pdf-noturno/modelo-estrutura.html` — esqueleto comentado da classe ESTRUTURA, **na linha elétrica**: capa sem fitas, fontes locais, os quatro padrões de SVG na paleta elétrica e com classe prefixada por diagrama. **Copiar e trocar o conteúdo; não recomeçar do zero, e não partir do HTML do último cliente.**

### Exemplares, para VER cada linha antes de escolher

Em `exemplos/`, cada um com o HTML ao lado e falando só do próprio modelo, sem dado de cliente:

| Exemplar | O que mostra |
|---|---|
| `EXEMPLO-NOTURNO.pdf` | o noturno puro: grafite, cobre, títulos em Palatino e corpo em Lato, números grandes, âncora, diagrama, bloco para copiar |
| `EXEMPLO-ELETRICO-A4.pdf` | ⭐ o elétrico em A4: capa, tabela de pedido e resposta, destaque, passos, diagrama, lista de arquivos e a coluna de estado |
| `EXEMPLO-ELETRICO-CELULAR.pdf` | o elétrico em 90 × 160 mm, uma ideia por tela |

Gerar de novo, na pasta do modelo: `python3 gerar_pdf.py exemplos/<arquivo>.html exemplos/<ARQUIVO>.pdf`. **Na mesma data:** o `noturno.css` passou a carregar a Lato de `fontes/` (sem ela caía para Arial) e a pedir a Palatino Linotype do Windows antes da Georgia, que é o par fiel da TeX Gyre Pagella; o `eletrico.css` ganhou a coluna de estado (`.estado` com `ok`, `pend`, `dono`), que era CSS escrito dentro de dois documentos reais.

---

*Regra da casa. Classes de documento: regra da casa. Roteado em `CLAUDE.md` §7, com gate em `00-core/COMPLIANCE-DE-OUTPUT.md`.*
