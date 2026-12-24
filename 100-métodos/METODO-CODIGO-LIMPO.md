# Código limpo na implementação e na revisão

> **Tipo:** método
> **Vigência:** 🟡 provisório até o primeiro uso real numa ferramenta própria (`00-core/roteador/operacao/CODIGO.md` §2).
> **Uso:** do primeiro exemplo de comportamento até a revisão da mudança. Serve a qualquer linguagem. Usamos as convenções e os comandos de teste do repositório que recebe o código.
> **Fonte:** Robert C. Martin e colaboradores, *Código Limpo*. As referências usam a página física do PDF digitalizado fornecido, contando a capa. Os exemplos e critérios de aceite abaixo são nossa aplicação.

## 1. Começar com algo que possa falhar

Descrevemos uma entrada, o resultado observável e a consequência de errar. Em uma correção, reproduzimos o defeito pela entrada real. Em código legado, registramos também uma saída válida que precisa sobreviver à alteração. Em um recurso novo, escrevemos o menor exemplo que distingue a implementação correta de uma que sempre devolve sucesso. Aproveitamos a suíte existente sempre que ela já faz essa distinção.

Antes de mexer na estrutura, distinguimos o comportamento vigente do comportamento contratado. Uma peculiaridade observada pode ser um defeito. Nesse caso, preservamos as saídas válidas e tornamos a alteração desejada explícita em outro teste. No estudo *SerialDate*, as fronteiras de datas e a ambiguidade do contrato são mais instrutivas que a porcentagem de linhas executadas. Bases nos caps. 9 e 16, pp. 124–135, 263–279.

## 2. Fazer o código dizer o que ele faz

| Durante a leitura percebemos que… | Aplicamos esta intervenção |
|---|---|
| Um nome exige abrir a implementação para descobrir a unidade ou o efeito. | Nomeamos a intenção. `segundos_de_fala` informa a unidade. `reservar_vaga` anuncia uma mudança de estado. Mantemos o vocabulário que o restante do projeto já usa. |
| Uma rotina valida argumento, calcula e grava enquanto a regra está escondida entre essas operações. | Mantemos o fluxo principal legível. Extraímos a decisão que conseguimos nomear e deixamos a gravação explícita no ponto de chamada. |
| Dois trechos decidem a mesma coisa e precisariam receber a mesma correção. | Reunimos a decisão e testamos seus chamadores. Se as razões para mudar diferem, conservamos a independência. |
| Um comentário explica um nome vago ou repete a próxima linha. | Melhoramos o nome ou a estrutura. Guardamos comentários para uma restrição verificável, uma escolha de compatibilidade ou um motivo que o código não consegue expressar. |
| Uma classe expõe o formato interno dos dados a todos os consumidores. | Oferecemos uma operação quando há uma regra a preservar. Um registro simples continua adequado para transportar dados sem comportamento. |
| O diff mistura uma regra nova com reorganização extensa. | Separamos mudança de comportamento e refatoração em passos verificáveis. Aplicamos o formatador do projeto e mantemos o restante do arquivo fora da alteração quando possível. |

Não há meta universal de linhas por função, quantidade de classes ou cobertura. Para avaliar uma extração, lemos novamente o chamador. Se o novo nome obriga o leitor a saltar entre arquivos para entender algo que antes cabia em uma expressão clara, reconsideramos a extração. Bases nos caps. 2–6, 10, 12 e 15, sobretudo pp. 26–58, 98–106, 168–173 e 248–262.

## 3. Dar um destino explícito a cada falha relevante

Na borda, validamos os dados que o chamador pode fornecer. No ponto que conhece o contexto, traduzimos o erro em um resultado acionável. Uma recusa esperada pode ser um retorno tipado. Uma infraestrutura indisponível pode ser uma exceção. Respeitamos o contrato e os idiomas da linguagem. Um `catch` que só registra e devolve sucesso pode deixar quem chamou sem saber se a operação aconteceu.

Para gravação, perguntamos o que sobra se a operação parar no meio. Quando há repetição ou concorrência, definimos o resultado de duas tentativas e onde o sistema garante essa propriedade. Um teste com relógio controlado ou sincronização explícita é mais informativo que inserir uma pausa até a falha sumir. Se duas ações precisam ocorrer como uma, a atomicidade deve cobrir o conjunto. O teste do adaptador real responde pela garantia que um substituto em memória só simula.

Nas dependências externas, escrevemos um teste curto para o comportamento da biblioteca que realmente usamos quando uma mudança dessa dependência puder quebrar o contrato. Bases nos caps. 7–8 (pp. 107–123), 11 e 13 (pp. 152–167 e 174–187), e no apêndice A a partir da p. 310. Limites, emergência e concorrência têm contribuições de James Grenning, Jeff Langr e Brett L. Schuchert.

## 4. Refatorar sem perder o ponto de comparação

1. Executar o teste que cobre a área. Se ele já falha, registrar como falha antes de atribuí-la à edição.
2. Fazer uma transformação com efeito identificável. Por exemplo, renomear a unidade, depois extrair a conversão repetida.
3. Rodar a verificação relevante. Se a transformação alterou uma saída que deveria permanecer, corrigir ou desfazer esse passo.
4. Introduzir a nova regra e observar a falha que ela resolve. Concluir pela entrada pública e pela suíte aplicável.

Os três estudos exercitam escolhas diferentes. Em *Args*, a repetição por tipo de argumento torna a mudança cada vez mais cara (cap. 14, pp. 188–247). No compactador de comparações do JUnit, algumas extrações perdem utilidade após a simplificação (cap. 15, pp. 248–262). Em *SerialDate*, testar os limites revela dúvidas sobre o próprio requisito (cap. 16, pp. 263–279). Usamos as heurísticas do cap. 17, pp. 280–309, para investigar um defeito específico.

## 5. Exemplo aplicado ao tempo de fala

A entrada do comando recebe o ritmo em palavras por minuto. A decisão é aceitar um número positivo e finito. A CLI traduz a recusa em mensagem e código de saída de erro antes de abrir o destino para escrita. Depois da validação, uma única operação calcula tanto o início de cada frase quanto o total:

```python
def segundos_de_fala(palavras, ritmo):
    return int(palavras / ritmo * 60)
```

O arredondamento para baixo preserva a saída do comando para os exemplos válidos. A função é interna e recebe a contagem não negativa produzida pelo próprio script e o ritmo já validado. Se expusermos essa função diretamente a novos consumidores, teremos de decidir e testar o contrato dessa nova entrada.

| Entrada pela CLI | Prova de aceite para a cópia de ensaio |
|---|---|
| Duas frases de quatro e duas palavras, 60 ppm | Segunda frase em 00:04. Total em 00:06. |
| Mesmo roteiro, 120 ppm | Segunda frase em 00:02. Total em 00:03. |
| Ritmo omitido | Manter o padrão de 170 ppm e comparar a saída inteira com a versão anterior. |
| Zero, negativo, texto, infinito, NaN ou opção sem valor | Sair com erro de ritmo. Preservar os bytes de um destino preexistente. |

Ao repetir o ensaio pelo comando original, tanto `--ppm -2` quanto `--ppm inf` terminaram com sucesso e substituíram o arquivo de destino. É por isso que a prova verifica o conteúdo do arquivo além do código de saída. A cópia com validação rejeitou os dois valores antes da gravação.

## 6. Decidir a revisão

**Pedimos correção** quando o código esconde uma falha relevante, duplica a regra que esta mudança precisa manter consistente ou declara um comportamento sem evidência pela entrada afetada. A revisão identifica a linha ou a fronteira, a entrada que revela o problema, o efeito e a menor correção que pode ser testada. Uma questão de preferência segue o estilo já adotado no projeto.

**Exceção temporária.** Se uma dependência antiga realmente impõe um contorno, deixamos explícitos o motivo, o alcance, o risco, a condição de retirada e a prova que protege o comportamento até lá. Uma pendência sem condição de retirada volta na revisão.

**Entrega em quatro linhas:** comportamento entregue · regra que agora tem um único dono · comando ou cenário executado e resultado · risco que ainda exige integração real, se houver. Em outro repositório, copie este Markdown e faça a instrução persistente de criação e revisão de código apontar para ele e para o método de Arquitetura Limpa.
