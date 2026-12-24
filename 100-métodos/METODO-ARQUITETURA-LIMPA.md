# Arquitetura limpa na mudança de código

> **Tipo:** método
> **Vigência:** 🟡 provisório até o primeiro uso real numa ferramenta própria (`00-core/roteador/operacao/CODIGO.md` §2).
> **Uso:** ao criar, corrigir ou revisar software. Começamos pelo comportamento e dimensionamos a fronteira pelo custo da mudança. Aplicável a um script, um monólito ou um serviço.
> **Fonte:** Robert C. Martin, *Arquitetura Limpa*. Os números abaixo indicam páginas físicas do PDF fornecido, contando a capa. As perguntas de revisão, os exemplos e os critérios de aceite são nossa aplicação.

## 1. Desenhar o percurso antes de abrir uma pasta nova

Partimos de uma frase que uma pessoa possa verificar. Por exemplo, “ao confirmar a última vaga, uma segunda tentativa recebe o resultado ‘lotado’”. Localizamos a entrada pública, o código que decide, o ponto de gravação e a saída que a pessoa recebe. Em um sistema existente, seguimos o percurso real e identificamos outros chamadores que dependem do mesmo contrato. Em um projeto novo, implementamos primeiro um percurso completo.

Anotamos o que precisa continuar verdadeiro e quem pode pedir uma mudança. No exemplo, a operação define a lotação, a equipe de interface escolhe o texto exibido e a persistência garante que duas gravações concorrentes respeitem o limite. São três motivos de mudança. Uma alteração de texto deveria alcançar apenas a apresentação. Aumentar a capacidade deveria ter um lugar identificável na regra.

**Saída desta etapa.** Uma linha com o resultado, uma com o percurso e uma com a regra que pode quebrar. Para um script de cálculo, essas três linhas podem caber na descrição da alteração. Base nos caps. 1–2, 7, 15 e 20, pp. 46–63, 113–120, 195–210 e 260–267.

## 2. Escolher a menor fronteira que protege a regra

| Situação encontrada | Decisão | Como conferir |
|---|---|---|
| Cálculo puro dentro de um comando | Dar nome ao cálculo e manter argumentos, leitura e impressão na entrada. Uma função no mesmo arquivo pode bastar. | Os mesmos dados produzem o mesmo resultado sem arquivo ou processo externo. |
| Uma regra é invocada por tela, API e importação | Dar à operação uma entrada comum. Cada canal converte seus dados de entrada e seu resultado. | Executar a mesma situação por dois canais produz a mesma decisão. |
| O banco, o relógio ou um SDK instável aparece dentro de uma decisão de negócio | Proteger o ponto de variação. A regra declara a operação mínima de que precisa. A implementação externa cumpre esse contrato. | A regra roda com uma implementação de teste. Um teste de integração verifica a implementação real. |
| Um limite completo custaria mais que a mudança já observada | Manter os módulos no mesmo processo. Registrar qual mudança faria valer a separação. | A API interna é pequena e a direção das dependências pode ser inspecionada. |
| Dois trechos se parecem | Comparar por que mudariam. Unificar se representam a mesma decisão. Manter separados se só coincidem hoje. | Uma mudança concreta desejada em um dos casos permite decidir se o outro deveria acompanhá-la. |

O custo de uma fronteira inclui código de conversão, manutenção e testes. Procuramos evidência de custo no problema atual, como precisar editar três canais para mudar uma regra. Um novo serviço se justifica por restrição concreta de implantação, operação ou escala. Bases nos caps. 13–16, 18, 24–25 e 27, em especial pp. 156–193, 219–221, 291–295 e 303–305.

## 3. Ler duas setas diferentes

Na confirmação de vaga, a execução pode seguir `HTTP → confirmar inscrição → reservar vaga no banco`. A decisão conhece a operação “reservar se houver vaga”. O adaptador SQL implementa essa operação. O ponto de inicialização conecta a implementação à decisão. Ao ler os imports, a política depende do contrato que expressa sua necessidade. O adaptador conhece esse contrato e a tecnologia de armazenamento.

Na fronteira passam identificadores, limites e resultados com significado para a operação. Um objeto de requisição HTTP, uma linha de ORM ou uma exceção do driver atravessando até a regra obriga o núcleo a acompanhar o mecanismo externo. Traduzimos esses dados na borda. Usamos visibilidade de módulo, compilador ou teste de dependências quando houver risco de uma chamada contornar a API. Bases nos caps. 11, 19, 22, 26 e 34, pp. 139–144, 253–259, 275–282, 306–311 e 380–403. O cap. 34 é de Simon Brown.

## 4. Usar SOLID para diagnosticar um defeito visível

| Princípio | Pergunta durante a revisão | Intervenção quando o problema existe |
|---|---|---|
| Responsabilidade única (SRP) | Quem pede as mudanças nessa unidade? | Separar decisões que respondem a atores diferentes e mudam por razões independentes. |
| Aberto/fechado (OCP) | Cada novo canal exige editar a política consolidada? | Preservar a política e criar um ponto de extensão onde a variação já se mostrou real. |
| Substituição (LSP) | Uma implementação aceita os mesmos dados e cumpre as garantias esperadas pelo consumidor? | Executar o mesmo conjunto de casos contra as implementações, incluindo recusas e falhas. |
| Segregação de interfaces (ISP) | O consumidor precisa conhecer operações que nunca usa? | Expor o contrato mínimo que atende à sua necessidade. |
| Inversão de dependência (DIP) | A regra central importa tecnologia volátil para funcionar? | Mover a escolha do detalhe ao ponto de composição. Tipos concretos estáveis continuam úteis. |

Ao organizar componentes, agrupamos o que muda e precisa ser entregue junto. Evitamos obrigar consumidores a depender de partes que não usam. Se dois componentes se importam mutuamente, procuramos a responsabilidade compartilhada ou a dependência que pode ser invertida. Uma pasta com o nome “domínio” só ajuda quando o código respeita esse limite. Bases nos caps. 7–14 e 34, pp. 113–193 e 380–403.

## 5. Provar o limite no lugar em que ele pode falhar

Para as vagas, testar elegibilidade em memória responde a uma pergunta. Disparar duas confirmações concorrentes no adaptador de persistência, com apenas uma vaga, responde a outra. O resultado esperado é uma confirmação e uma recusa, com exatamente uma ocupação gravada. Uma implementação que consulta o saldo e grava depois, em operações independentes, pode passar no teste da regra e perder a última vaga na integração. A garantia deve ser atômica no armazenamento. Por fim, um teste pela entrada real confere a tradução dos dois resultados.

Em um cálculo local, podemos encerrar com uma prova menor. Nosso comando de duração lê frases e escreve o segundo em que cada uma começa. Na proposta ensaiada, a CLI valida o ritmo antes de escrever. A regra recebe a contagem de palavras anteriores e o ritmo válido e devolve os segundos inteiros de fala. Alterar a mensagem de erro toca a CLI. Alterar o arredondamento toca o cálculo. Bases nos caps. 23 e 28, pp. 285–290 e 323–328. A última vaga e o cálculo são aplicações nossas.

**Exemplo reproduzível no espelho.** Salve as três linhas seguintes como `roteiro.md` em uma pasta de ensaio. Na raiz do projeto, use o caminho desse arquivo e um destino de ensaio no comando abaixo.

```text
# BLOCO 1
### D01 · Abertura
Um dois três quatro. Cinco seis.
```

```sh
python3 "40-operacao-rotinas/ferramentas/tempo-vsl.py" "roteiro.md" "tempo.md" --ppm 60
```

Com os dois caminhos do exemplo relativos à raiz, a segunda frase deve começar em `00:04` e a tabela terminar com `6 palavras · 00:06`. Repetindo a 120 ppm, os valores são `00:02` e `00:03`. Para reproduzir a decisão em um projeto sem esse script, a prova mínima independente roda em Python:

```python
def segundos_de_fala(palavras, ritmo):
    return int(palavras / ritmo * 60)

assert segundos_de_fala(4, 60) == 4
assert segundos_de_fala(6, 120) == 3
```

O cálculo pressupõe ritmo já válido. O [método de Código Limpo](METODO-CODIGO-LIMPO.md) detalha a validação na entrada, a preservação do arquivo de destino e a prova de regressão.

### Critério de revisão

Pedimos correção quando **uma regra que se decidiu proteger importa a tecnologia da borda**, ou quando **uma garantia de integração que a entrega anuncia foi verificada apenas com um substituto em memória**. O revisor indica a dependência ou o cenário, o efeito concreto e uma forma de reproduzir. Se a escolha simples atende ao contrato, registramos esse fato e encerramos.

## 6. Escolher a prova pelo tipo de entrega

| Entrega | O que precisamos observar para aceitá-la |
|---|---|
| Sistema, API ou script | Exercitar a entrada usada pelo consumidor. Conferir o resultado esperado, uma falha relevante e o estado resultante dos dados. Se há consumidores antigos, incluir o contrato afetado na prova. |
| Serviço, worker ou rotina destinada a VPS | Selecionar os riscos aplicáveis, como reinício, repetição de trabalho e dependência indisponível. Em um worker que grava antes de confirmar a mensagem, interromper nesse intervalo em ambiente de teste, reiniciar e reenviar o mesmo item. Conferir quantos efeitos foram gravados, qual foi o destino da mensagem e como localizar a tentativa nos logs. |
| Otimização de ferramenta ou do próprio repo | Registrar o gargalo, a métrica e a carga usada. Repetir a mesma carga com as mesmas condições antes e depois, incluindo o estado de cache quando relevante. Comparar também a saída ou o estado produzido. Informar os dois valores com unidade. Se a variação entre execuções encobrir o ganho, registrar o resultado como inconclusivo. |

Para declarar um serviço **pronto para implantação**, identificar a configuração necessária, as permissões mínimas, o sinal de saúde que demonstra trabalho útil e o procedimento de reversão compatível com o estado dos dados. Registrar onde cada prova foi executada. Uma execução local comprova o cenário exercitado naquele ambiente. Operar infraestrutura depende da alçada do repositório em que o trabalho ocorre.

### Como usar em outro repositório

Copie `METODO-ARQUITETURA-LIMPA.md` e `METODO-CODIGO-LIMPO.md` para a mesma pasta de métodos no destino. Por exemplo, se a pasta for `docs/metodos/`, faça as instruções do agente apontarem para os dois caminhos completos nessa pasta nas tarefas de implementação, correção e revisão. Na primeira mudança, registre entrada real, regra protegida, dependência externa relevante e prova executada. Cada repositório define seus próprios comandos de teste.
