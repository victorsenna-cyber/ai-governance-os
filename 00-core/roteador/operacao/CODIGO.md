# ÁRVORE OPERAÇÃO · segundo nível · código

> **Tipo:** trilho (segundo nível) · **Carrega-se quando:** a linha de código da `00-core/roteador/ARVORE-OPERACAO.md` (ou a ponte da `ARVORE-CASA.md`) respondeu ao pedido. Não se carrega sozinho.
> **O que é:** a linha de código por extenso, da integração do método de engenharia de código. A árvore guarda o resumo que roteia (sinais → os dois métodos → vetos); aqui está o caminho inteiro. **Mudou uma, muda a outra no mesmo ato.**

## §1. Código de sistema, serviço e ferramenta 🟡

**Sinais:** criar, corrigir, refatorar, revisar ou otimizar código de **sistema** (app, API, script, CLI), de **serviço destinado a VPS** (worker, rotina, fila, webhook) ou de **ferramenta do repositório** (desta Governança ou de repositório vivo de cliente e de parceiro); bug, "corrige a API", "responde sucesso e não gravou", "o worker duplicou depois do reinício", "refatora isso", "revisa esse código", "otimiza o verificador"

**Carga, na ordem do processo:**
1. **Antes de editar e antes de definir dependências:** `100-métodos/METODO-ARQUITETURA-LIMPA.md` §1 a §4: a entrada real, o percurso, a regra a proteger e quem pede mudança nela (§1); a menor fronteira suficiente (§2); as duas setas, execução e dependência (§3); SOLID só para diagnosticar defeito visível (§4). Saída: três linhas, o resultado, o percurso e a regra que pode quebrar.
2. **Na implementação e na revisão:** `100-métodos/METODO-CODIGO-LIMPO.md`: começar com algo que possa falhar, pela entrada real (§1); nomes e estrutura que dizem o que o código faz (§2); destino explícito de cada falha relevante, atomicidade e repetição (§3); refatorar sem perder o ponto de comparação (§4); decidir a revisão (§6).
3. **A prova:** escolhida pelo `METODO-ARQUITETURA-LIMPA.md` §6, pelo tipo de entrega (sistema, API ou script · serviço, worker ou rotina de VPS · otimização de ferramenta ou do próprio repo), e executada **pela entrada afetada**, com os comandos de teste do repositório em que o código mora. Onde o limite pode falhar, a prova é no adaptador real (§5).
4. **Entrega em quatro linhas** (`METODO-CODIGO-LIMPO.md` §6): comportamento entregue · regra que agora tem um único dono · comando ou cenário executado e resultado · risco que ainda exige integração real.
5. **Onde o código mora decide o resto:** kernel ou ferramenta desta Governança (gate, hook, verificador, `40-operacao-rotinas/ferramentas/`) → **segue também a `ARVORE-CASA.md`**: backup antes se for kernel (`CLAUDE.md` §5.2) e fecho com `40-operacao-rotinas/ferramentas/verificar-propagacao.py` em ✅ · repositório vivo de cliente ou de parceiro → edita-se só no clone da pasta dele, listado no `repositorios.json`, e publica-se pelo `sincronizar.py` (`CLAUDE.md` §11.6) · serviço que roda no servidor → a alçada abaixo, e o procedimento de servidor do repositório quando tocar nele.

**🔴 Veto:**
- 🔴 **entrega dada como pronta sem prova pela entrada afetada**: sistema, API ou script sem a entrada do consumidor, uma falha relevante e o estado dos dados; serviço sem o risco aplicável exercitado (reinício, repetição de trabalho, dependência indisponível); otimização sem a mesma carga antes e depois, a saída comparada e os dois valores com unidade (variação que encobre o ganho se registra como inconclusiva)
- regra que se decidiu proteger importando a tecnologia da borda (Arquitetura Limpa §5, critério de revisão)
- garantia de integração que a entrega anuncia verificada só com substituto em memória
- falha relevante escondida (o `catch` que registra e devolve sucesso) · regra que esta mudança precisa manter consistente, duplicada · comportamento declarado sem evidência pela entrada afetada (Código Limpo §6)
- exceção temporária sem motivo, alcance, risco, condição de retirada e prova que proteja o comportamento até lá
- serviço declarado **pronto para implantação** sem configuração necessária, permissões mínimas, sinal de saúde que demonstra trabalho útil e reversão compatível com o estado dos dados (Arquitetura Limpa §6)
- 🔴 **operar infraestrutura compartilhada (deploy, VPS, serviço que roda sozinho, DNS, chave, agendador do Windows) fora da alçada do `CLAUDE.md` §5.2, item 5:** código se escreve e se testa; ligar é do {{OPERADOR}}, salvo quando o pedido dele já nomeia o resultado em funcionamento, e aí o teste antes de ligar é nosso

## §2. Vigência e ensaio de roteamento

- **Vigência provisória** (🟡, `CLAUDE.md` §7.1, item 4) até o primeiro uso real, que nunca é cliente (item 4): **uma ferramenta nossa**: o próximo conserto num script de `40-operacao-rotinas/ferramentas/` ou num serviço próprio, o que vier primeiro. Código de cliente vem depois, já com o método em ✅. No primeiro uso, registra-se no `STATUS.md` a entrada real, a regra protegida, a dependência externa relevante, a prova executada e o que ficou sem verificação.
- **Ensaio de roteamento:** três pedidos que não citam os métodos têm de trazer a sessão a esta linha. "Corrija uma API que responde sucesso mesmo quando a gravação falha." · "Prepare um worker que pode receber a mesma mensagem após um reinício." · "Otimize o verificador do nosso kernel." (este também passa pela CASA e pela conferência de propagação).
