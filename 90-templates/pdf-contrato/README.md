# PDF CONTRATO · modelo 14 do catálogo

> **Tipo:** blueprint (casca de contrato + gerador) · **Alçada:** {{OPERADOR}} · **Estado:** 🟡 provisório até o primeiro contrato assinado sair por ele
> **Número no catálogo:** 14 (`../CATALOGO-PDF.md`) · **Rota:** `00-core/roteador/ARVORE-JURIDICO.md`

## 1. O que é

A casca de todo contrato, termo e aditivo que sai da casa para assinatura. Só a casca: **o texto jurídico entra sem mudar uma vírgula**, e o gerador confere isso sozinho, comparando o texto do PDF pronto com o do `.md`, caractere a caractere.

| Peça | Como é |
|---|---|
| Papel | branco, A4. Só tinta `#0F1013` e sinal `#FF6B35` |
| Fundo | o **C de linhas escritas** do kit (símbolo secundário), 128 mm, 9% de tinta, em toda página |
| Topo | a assinatura do kit (laço + Continuum + AI SYSTEMS), em uma cor, em toda página, com o desenho da variante |
| Fim | o desenho da variante + a identificação curta do contrato + **Página X de Y** |
| Corpo | Inter 9,7 pt, alinhado à esquerda; título e cláusula em Inter Tight; número da cláusula pendurado à esquerda |
| Campo em aberto | `[assim]` ou `{{assim}}`: fundo laranja claro, fio laranja. Havendo um, o rodapé diz **MINUTA** e quantos são |
| Assinaturas | linha desenhada no lugar dos sublinhados, com o que estiver escrito ao lado; o bloco não se parte entre páginas |
| Capa | não tem |

## 2. As três variantes do topo e do fim

| | Nome | Como é | Quando |
|---|---|---|---|
| **b** ⭐ | **Fita a 30 graus** | faixa de tinta com a assinatura em branco, cortada no ângulo do laço, com o verso da fita em laranja | **o padrão** (sem `--variante`) |
| a | Linhas escritas | as barras do próprio C saem pela borda, com o cursor laranja | alternativa: a mais leve de tinta |
| c | Fio e cursor | assinatura ao centro, um fio na largura do texto e um traço laranja | alternativa: nada encosta na borda, imprime igual em qualquer impressora |

As três ficam no `ornamentos.py`. Trocar o padrão é uma linha (`PADRAO`), e é decisão do {{OPERADOR}}.

## 3. Como gerar

```
python3 -X utf8 gerar_contrato.py contrato.md saida.pdf --id "Contrato de Assessoria · Cliente"
    --paginas pasta/     grava todas as páginas em PNG, para olhar antes de enviar
    --exigir-completo    a versão que vai para ASSINAR: reprova se sobrar campo em aberto
    --interno            a versão para o NOSSO advogado: mantém nota interna e pontos de revisão
    --variante a|c       as alternativas da tabela acima
    --letra-maior        corpo de 11 pt no lugar de 9,7 (título, cláusula e tabela acompanham): para a conta que pede letra maior
```

Precisa de `markdown`, PyMuPDF e Chrome 131 ou mais novo (é ele que escreve o "Página X de Y"). O HTML sai ao lado do PDF, com as fontes embutidas.

| Momento | Comando | O que sai |
|---|---|---|
| minuta para o {{OPERADOR}} ler ou para negociar | sem argumento | campos marcados, MINUTA no rodapé |
| para o nosso advogado | `--interno` | o mesmo, com as notas internas e as marcas de revisão à vista. **Nunca vai à outra parte** |
| para assinar | `--exigir-completo` | só sai se não sobrar campo. É este que vai ao serviço de assinatura eletrônica |

## 4. O que o gerador faz com o `.md`

| No `.md` | No PDF |
|---|---|
| tudo antes do primeiro `## ` ou, se houver, tudo até a linha `<!-- CONTRATO: ... -->` | **cortado**: é o cabeçalho para a casa |
| `*(Nota interna: ...)*`, o bloco "Pontos para o advogado (rodapé interno)", o sinal de balança, a marca `[REVISÃO DE ADVOGADO...]`, a citação "**Nota da minuta**", a linha final `*Template criado...*` | **cortados** na versão para a outra parte, e listados na saída; **mantidos** com `--interno` |
| `# Título` e a linha curta logo abaixo | título e subtítulo do instrumento |
| `## Título` (quando não há `# `) | título do instrumento |
| `## Anexo ...` | anexo, em página nova |
| outro `## ` | seção |
| `### ` | cláusula |
| `1.1.`, `5.1-bis.`, `a)` no começo da linha | número pendurado. **A numeração é a do texto; o gerador nunca renumera** |
| `**CONTRATADO:** ...` | bloco das partes |
| `[campo]`, `{{campo}}` | campo em aberto: marcado e contado |
| `[campo: duração]` | campo de formulário de anexo (preenche-se depois): marcado, não conta |
| `- [ ] opção` | caixa de marcar |
| `_____ Nome` | linha de assinatura, com "Nome" embaixo (CPF e CNPJ não se partem na linha) |
| tabela | cabeçalho repetido quando a tabela vira a página; a conferência de texto aceita essa repetição e a conta na saída |

## 5. O que o gerador confere (reprova com código de saída 1)

1. **Texto idêntico ao `.md`**, caractere a caractere, fora o que foi cortado.
2. **"Página X de Y"** escrito em toda página.
3. **Campo em aberto**, quando `--exigir-completo`.
4. Fonte Type3, página em branco e página rala: as conferências do `../pdf-noturno/gerar_pdf.py`, que este gerador importa. A página de assinaturas fica fora da régua de página rala.
5. **Anexo que deixa página rala:** cada anexo abre página nova; se isso deixar o fim de um anexo sozinho numa folha, o gerador refaz sozinho com os anexos em sequência (separados por um fio) e diz isso na saída.
6. Identificação do rodapé longa demais (ela mora dentro da faixa na variante B): o gerador encurta a marca de minuta e, se ainda não couber, para e pede um `--id` menor.

## 6. A marca

A assinatura, o laço e o C **não estão desenhados aqui**: o `ornamentos.py` os lê de `945-branding/01 - identidade visual/logo-continuum/kit-final/svg/` a cada geração. Marca mudou no kit, gera-se de novo. O que o `ornamentos.py` desenha é só o ornamento, com medidas lidas do próprio C (comprimento das linhas, cursor, passo) e o ângulo do laço. Não girar, não recolorir, não redesenhar, não colar à mão (`../CATALOGO-PDF.md`, "O que vale para todos").

⚠️ **Sem a pasta do kit, o gerador não roda:** ela guarda os SVGs da marca (`assinatura-horizontal-uma-cor-preto.svg` e `-branco.svg`, `simbolo-simplificado-uma-cor-preto.svg`, `secundario-uma-cor-preto.svg`). Instância nova põe ali o kit da própria marca, com os mesmos nomes, antes do primeiro contrato.

## 7. Regras

- **Parte-se do `.md`**, nunca do HTML de outro contrato. CSS novo por contrato não existe; defeito se corrige em `contrato.css` ou no gerador.
- **O que vai para assinatura sai com `--exigir-completo`.** Contrato com campo em aberto, ou fora deste gerador, reprova no gate (`100-métodos/METODO-GATE-DE-CONGRUENCIA.md` §3; `10-skills/juridico/contratos.skill.md` §3).
- **A versão `--interno` não sai da casa**, a não ser para o nosso advogado.
- **Olhar as páginas** (`--paginas`) antes de enviar: o gerador mede, não lê.
- **Contrato de cliente mora em `clientes/<Cliente>/entregaveis/<AAAA-MM-DD - nome>/`**, com o `.md` junto e linha no `entregaveis/README.md`.
- O gate de advogado do `80-juridico/POLITICAS-JURIDICAS.md` §0 não muda com o modelo: a casca não revisa texto.

## 8. Arquivos

| Arquivo | Papel |
|---|---|
| `gerar_contrato.py` | o gerador e as conferências |
| `ornamentos.py` | lê o kit e desenha o topo e o fim das três variantes |
| `contrato.css` | a folha de estilo |
| `modelo-contrato.html` | o esqueleto que o gerador preenche |
| `fontes/` | Inter Tight 700 e 800, Inter 500 e itálico, JetBrains Mono 400, estáticas (as demais Inter vêm de `../pdf-noturno/fontes/`) |
| `exemplo/AMOSTRA-CONTRATO-ASSESSORIA.md` | a fonte das amostras: o texto do `80-juridico/contratos/TEMPLATE-CONTRATO-ASSESSORIA.md` com dados fictícios. O PDF, o HTML e as páginas em PNG não vêm no template: geram-se dela, com o kit no lugar (`python3 -X utf8 gerar_contrato.py exemplo/AMOSTRA-CONTRATO-ASSESSORIA.md exemplo/MODELO-14-CONTRATO.pdf --paginas exemplo/paginas/`) |
