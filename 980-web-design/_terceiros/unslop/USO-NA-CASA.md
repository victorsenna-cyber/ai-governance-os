# USO NA CASA · unslop · ler ANTES do SKILL.md

> Skill de terceiro (Damir Sokolovsky, CC BY 4.0), em cópia congelada. Origem e impressões digitais em `ORIGEM.md`. Fonte destas regras: o veredito de CIO que autorizou a entrada do componente (item 6 da lista fechada, `CLAUDE.md` §5.2).

**Para que serve:** polir tela (painel, app, página) para tirar a cara de "feito por IA". Ninguém a "instala": ela se lê de propósito, por este caminho, quando a tarefa é polir uma interface (`00-core/roteador/ARVORE-ESCRITA.md`, linha "polir tela").

## As cinco regras
1. **Aponta texto, não troca.** Pontuação e caixa de rótulo de interface podem mudar. Título, chamada, promessa, alegação e conteúdo que o contrato do cliente protege nunca mudam: a copy tem dono (Regra Nº 0).
2. **Onde existe espec, a direção é a espec.** Roda no modo de polimento que a própria skill prevê para tela já desenhada: mantém paleta, tipo, layout e visual. O que a espec decidiu entra na auditoria como "mantido, com o motivo", não como defeito (efeito de assinatura, animação de identidade e fonte escolhida ficam).
3. **O forte dela são as checagens objetivas:**
   - grade de 4 px;
   - itens iguais com tamanho igual;
   - colunas alinhadas;
   - raio interno igual ao externo menos o espaçamento;
   - número sempre no mesmo formato;
   - contraste de 4,5:1;
   - foco visível;
   - nada de `transition-all` nem de animar largura e altura.
4. **Quando ela manda parar e esperar, quem responde é o dono da espec.** Não é {{OPERADOR}} nem o cliente: é quem escreveu a espec da tela.
5. **Fica fora:**
   - os scripts, que não foram copiados;
   - a captura de site;
   - o vídeo;
   - a geração de imagem paga;
   - a instalação como plugin;
   - qualquer biblioteca nova no produto.

## Quem roda e como
- **Quem roda:** o modelo que coda a tela, com brief do dono da espec.
- **Primeiro:** só a auditoria. O dono da espec separa o resultado em três colunas: defeito objetivo (corrige), decidido pela espec (mantém) e texto (não se toca).
- **Depois:** corrige-se só a primeira coluna, com captura de antes e depois e os testes passando. O dono da espec decide o que sobe.
- **Página de venda com tráfego:** só como passe visual depois do circuito de página, e nunca no ar sem teste lado a lado.

## Ordem de uso
1. Tela de produto de cliente já desenhada com espec, sempre em cópia.
2. Sistema interno de cliente, em cópia.
3. Os painéis da casa.
4. Produto feito com parceiro, só combinado com ele.
5. As páginas de venda, por último.
