# MÉTODO — AUDITORIA POR SISTEMA REPRESENTACIONAL

> **Tipo:** gate · secundário: framework (§1 a §3), método (§4) · **Origem:** casa de origem do template · **Alçada:** {{OPERADOR}} · **Quem decide a auditoria:** o modelo de topo (Fable)
> 🟡 **Provisório: vigente para executar.** Rodado na casa de origem contra casos reais antes de vir ao template; definitivo aqui quando a primeira peça **nascer** sob ele neste repositório.
> **O que é:** o gate que audita a peça **no sistema em que ela é recebida** (olho, ouvido, mão, palavra), e não só no texto.
> **Por que existe:** o anti-slop já era critério na escrita. No visual, sucessivas passadas de lista de acabamento acharam dezenas de defeitos objetivos e nenhuma perguntou se a tela **lê como máquina** ou **se reconhece como outro produto**. Cor de assistente e objeto de vidro no centro da tela passaram por todas.

**A regra, como foi instituída:** a auditoria anti-slop não para no texto; a diferença entre a escrita, que já era critério, e a interface é o **sistema representacional**, e o kernel integra a programação neurolinguística (auditoria por sistemas representacionais) como gate.

---

## 0. A TESE

> **Toda peça é recebida por um sistema antes de ser entendida. Audita-se em cada sistema em que ela chega, e o anti-slop vale em cada um.**

O texto pode estar limpo e a peça reprovar: o olho leu "feito por IA" ou "é o app tal" antes da primeira palavra. O que reprova na escrita (o genérico que denuncia máquina, a frase que serviria a qualquer marca) tem equivalente exato na cor, na forma, no movimento e no som.

## 1. OS SISTEMAS (fonte: *Manual de PNL*, o livro; páginas abaixo são as do livro)

| Sistema | O que é, no Manual | Na peça |
|---|---|---|
| **Visual (V)** | "imagens lembradas ou construídas" (parte 1) | cor, forma, luz, composição, tipografia como desenho |
| **Auditivo (A)** | "música interna, falar consigo, vozes" (parte 1) | voz, trilha, efeito, ritmo de fala, silêncio |
| **Cinestésico (C)** | "tato, consciência corporal, equilíbrio, emoções" (parte 1) | movimento, toque, peso do gesto, ritmo de uso, resposta sob o dedo |
| **Digital (D)** | pensa "em linguagem e em símbolos abstratos" (parte 1); a linguagem é "sistema representacional secundário" (parte 3, p. 153) | o texto, o número, o rótulo, o argumento |

Três réguas do Manual que este método herda:
- **Sistema é preferência, não identidade** (p. 68). Aqui se audita **o canal da peça**, nunca se rotula a pessoa.
- **Submodalidade é o volume dentro do canal**: brilho, cor, tamanho, distância e movimento no visual; volume, ritmo e tom no auditivo; temperatura, pressão e textura no cinestésico (a metodologia de extração de linguagem do público). **A direção de arte sai das submodalidades do público, não de gosto.**
- **Incongruência entre sistemas é sinal** (parte 4, p. 252: "Posso *ver* que é uma boa ideia, mas algo *me diz* que não vai funcionar"). Peça que diz uma coisa num canal e outra no outro perde nos dois.

O Manual nomeia V, A, C, O e G; "digital" é o nome que usamos para o quarto canal (o da metodologia de extração de linguagem). O termo "auditivo-digital" não está no Manual e não se usa aqui.

## 2. O QUE CADA PEÇA ACIONA

Audita-se em **todos** os sistemas marcados, começando pelo que chega primeiro (em negrito).

| Peça | V | A | C | D |
|---|---|---|---|---|
| Copy, mensagem, e-mail | | ritmo lido | | **●** |
| Página | **●** | | rolagem, toque | ● |
| Tela de app ou sistema | **●** | o que ela diz em voz alta | **●** | ● |
| Criativo estático | **●** | | | ● |
| Motion, vídeo, VSL com imagem | **●** | ● | ● | ● |
| Áudio, VSL falada, podcast | | **●** | | ● |
| Documento, PDF, proposta | ● | | | **●** |

**O auditivo de uma tela muda não é o som.** É o que ela diz quando lida em voz alta: o rótulo do comando, a resposta imediata, o anúncio de estado, o nome acessível. Tela sem áudio também se audita nesse canal.

## 3. POR SISTEMA: O SLOP E O CRITÉRIO

**Slop** é o genérico que denuncia máquina ou cópia. **Critério** é o que é da marca e do público, com fonte.

### 3.1 Visual

| Veto | O que reprova |
|---|---|
| **V1** | **Violeta, roxo ou anil de assistente** como cor dominante ou de marca. Mede-se pelo matiz **na tela** (250° a 300°), nunca por lista de hex: a busca por hex de catálogo deu zero numa tela que o {{OPERADOR}} leu como roxa |
| **V2** | **Degradê entre duas cores, brilho, halo ou reflexo sem fonte de luz declarada** na espec |
| **V3** | **Orbe, esfera, cristal, gema ou "objeto vivo"** que pensa, respira ou flutua no centro da tela |
| **V4** | **Silhueta reconhecível de referência:** posta ao lado da referência, um terceiro diz o nome do outro produto. **Da referência se modela a classe** (o tipo de tela, a hierarquia, o papel do acento), **nunca a forma** (planta, objeto-assinatura, paleta, tipografia, proporção, estilo, **e a sequência de telas**: cobertas as marcas, dois quadros seguidos ainda dizem a referência). É a Regra Nº 2 no visual. Convenção isolada (lista por data, cartão com título e preço) não basta para vetar |
| **V5** | **Vidro como identidade:** desfoque e transparência como material da marca. Desfoque com função (barra sobre conteúdo que rola, fundo de diálogo) não reprova |
| **V7** | **Sinal onde não há sinal:** cor de aviso num rótulo que não avisa nada, ornamento que ocupa o mesmo lugar qualquer que seja o número, formas iguais prometendo a mesma profundidade para coisas de peso diferente |
| **V6** | **Tela sem dono:** coberto o logotipo e o texto, nada diz de quem é nem para quem. Reprova em peça que sai; em ferramenta interna, anota-se |

**Critério:** o que o público descreve como brilhante, próximo ou quente é o que a peça torna assim (fonte `D`, apontável) · cada cor tem um papel escrito · a marca tem um material nomeado · a referência está declarada com **o que se modelou e o que ficou de fora**.

### 3.2 Cinestésico

| Veto | O que reprova |
|---|---|
| **C1** | **Movimento sem causa:** anima sem que nada tenha acontecido (laço, respiração decorativa, flutuação, brilho que passa) |
| **C2** | **Celebração antes da ação:** confete, revelação, medalha ou conquista por abrir, cadastrar ou chegar. Recompensa só depois do ato que o produto existe para provocar |
| **C3** | **Gesto sem o peso da consequência:** o que sai de casa, apaga ou cancela acontece com o mesmo gesto, no mesmo lugar e com a mesma cara de uma ação trivial (Enter de hábito, botão igual e colado, foco que cai sozinho no "Enviar") |
| **C4** | **Mão ignorada:** controle que não responde sob o dedo, ou estado que muda sem a mão pedir (filtro que troca sozinho) |
| **C5** | **Desvio entre o pedido e a coisa:** cerimônia obrigatória entre o toque e o que se pediu (tocou "Começar" e recebeu uma apresentação com outro "Continuar"), ou foco que fica na tela de trás quando outra abre por cima |

**Critério:** todo movimento tem causa e direção, dura o que a espec diz e desliga com movimento reduzido · o peso do gesto cresce com a consequência · o ritmo é o de quem usa, onde usa (de pé no pátio, no celular, com pressa).

### 3.3 Auditivo

| Veto | O que reprova |
|---|---|
| **A1** | **Voz sem direção:** sintética ou lida, cadência plana, sem pausa onde a peça vira |
| **A2** | **Trilha de catálogo** que sobe sozinha na virada emocional, e efeito de interface sem causa (whoosh, ding) |
| **A3** | **Nome próprio, termo do público ou número dito errado** |
| **A4** | **A fala promete o que ainda não existe:** anuncia "salvo", "enviado" ou "vou te lembrar" antes de o efeito existir, ou sem que ele vá existir |
| **A5** | **Comandos idênticos em voz alta:** vários "Mostrar mais", "Editar" ou "Abrir" sem dizer sobre qual registro agem |

**Critério:** a voz é a de quem assina · volume, ritmo e tom vêm das submodalidades da pessoa · o silêncio fica onde a fala pede.

### 3.4 Digital

O gate da palavra já existe e não se repete aqui: anti-slop (módulo 04 da `10-skills/copywriter-senior-continuum/`) e os 11 passes. **O que este método acrescenta é o texto que mora dentro de outro canal**, e que nunca passava por gate:

| Veto | O que reprova |
|---|---|
| **D1** | **Rótulo de catálogo na tela:** "Bem-vindo de volta!", "Tudo pronto!", "Vamos começar", vazio com frase que serviria a qualquer app |
| **D2** | **Número que não diz o que é:** feito somado a previsto, valor sem unidade, total sem fonte, número em destaque sem a condição que o sustenta. Quem audita tem de conseguir apontar o dado ou a regra por trás dele |
| **D3** | **Mensagem que aponta a causa errada** (lista vazia por filtro que culpa a fonte do dado) ou **estado sem nome** (item sem dono lido como dívida de outro) |

### 3.5 Entre sistemas

| Veto | O que reprova |
|---|---|
| **X1** | **Incongruência:** o texto promete calma e a tela pisca · a copy é da marca e a tela é de outro produto · o som comemora e nada aconteceu |

## 4. O PROCEDIMENTO

1. **Declarar os sistemas** que a peça aciona (§2) e qual chega primeiro.
2. **Declarar a referência:** o nome dela, o que se modelou (a classe) e o que ficou de fora (a forma). Sem referência escalada, é teste, e se escreve assim (Regra Nº 2).
3. **Auditar pelo canal, não pelo código.** Tela: renderizada, na largura de uso, de preferência no aparelho. Movimento: visto em vídeo ou ao vivo. Som: ouvido. Cada veto sai com prova que deixa repetir a observação: **o estado anterior, a ação, o estado obtido** e a captura, o tempo do vídeo ou o arquivo e a linha. Onde só há semelhança de estilo, registra-se o risco e a peça de comparação, não o veto.
4. **O teste do logotipo coberto.** Tapa-se o logotipo e o texto e pergunta-se: *de quem é isso, e quem fez?* Resposta "uma IA" ou o nome de outro produto reprova (V4, V6).
5. **Conferir entre sistemas** (X1).
6. **Só depois, o acabamento.** A `unslop` (`980-web-design/_terceiros/unslop/USO-NA-CASA.md`) é uma das listas do passo de acabamento visual. Ela não substitui este método e não roda antes dele.

## 5. O VETO, BINÁRIO

| Destino da peça | Reprova |
|---|---|
| **Sai da casa** (cliente, público do cliente, nosso público) | **qualquer veto do §3** |
| **Ferramenta interna** (painel, sistema de operação) | **V4, C3, C4, A4, D2 e D3** reprovam; os demais viram fila com dono e data |

**A exceção se escreve antes, com fonte.** Um marcador pode ficar quando é da marca por decisão registrada e com fonte no público (a cor da marca do cliente é violeta; o vidro é o material nomeado da direção). Exceção escrita depois da auditoria é desculpa, e não vale.

## 6. QUEM AUDITA, E COM O QUÊ

- **Decide: o Fable** (criativo, interface e motion). **Quem produziu não audita a própria peça.**
- **Leitura independente:** outro modelo (o Codex, por exemplo) pode auditar em paralelo, como proposta; compara-se **depois** de a nossa estar escrita, para não ancorar. Na casa de origem, a primeira leitura independente trouxe o que a principal não via: o auditivo da tela muda, os vetos V7, A4, A5 e C5, a sequência dentro do V4 e a forma do registro de prova.
- **Ferramenta mede o que é medível:** matiz dominante e degradê por código, contraste, alvo de toque, contagem de chamadas num gesto. **O resto é olho, ouvido e mão.**
- **Captura** em `.jxl`, pela bancada da peça, com dado fictício.

## 7. ONDE ENTRA NA ORDEM

| Peça | Momento |
|---|---|
| Página | na direção (etapa 2 do circuito da `ARVORE-ESCRITA.md` §6) e de novo no gate de publicação (etapa 5) |
| Tela de produto | antes da espec visual virar código (degrau 5 do `METODO-DESENHO-DE-PRODUTO.md`) e antes de ir ao cliente |
| Criativo estático | no gate visual do kit de marca |
| Motion e vídeo | no roteiro visual, antes do render final |
| Áudio | no corte, antes de publicar |

## 8. CASO REAL

Na casa de origem, o método rodou de forma retroativa contra peças que já tinham passado pela `unslop`: um app de cliente reprovou no visual (V1, V2, V3, V4, V5) e no movimento (C1, C2); painéis internos reprovaram em V4 pelo documento e em C3, D2 e D3 no uso; outras duas peças passaram no visual e reprovaram em gesto e em rótulo (C3, C4, D3). O registro daquela rodada é da casa e não vem ao template. **O primeiro caso real deste repositório se registra aqui**, com data, peça, sistemas auditados, vetos e prova (§4, passo 3).

## 9. A RÉGUA NA TABELA DE VETOS

`METODO-GATE-DE-CONGRUENCIA.md` §3, linha deste método. Régua que não está lá não é checada.
