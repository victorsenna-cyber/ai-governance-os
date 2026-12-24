-- Caixa: "Paguei", "Recebi" e "Classificar" pela tela.
-- Rodar uma vez no SQL Editor do projeto Supabase do painel. Leva as ações do 021-acao-reabrir.sql e do 022-acao-novo-marco.sql:
-- se eles ainda não rodaram, basta este (o banco muda uma vez só).
--
-- A tela só registra o que o operador declara com o clique dele: que pagou, que recebeu, de que conta e categoria é um lançamento.
-- Não move dinheiro, não cobra, não manda mensagem. A fonte continua sendo o .md; a ponte, pelo acoes_do_painel.py, escreve lá.
--
-- O que muda:
--   alvo novo 'financeiro' (só com as ações 'baixa' e 'classificar'; e essas duas, só com ele)
--   baixa        A pagar · A receber. ref = o id da conta no Caixa; valor = a data em que pagou ou recebeu (AAAA-MM-DD);
--                nota = JSON { tipo: pagar|receber, valor: número > 0, contraparte, descricao, vencimento, conta, recorrencia, unitario }.
--                A ponte fecha a linha em 940-operador/FINANCAS.md §3/§5 ou em 45-financeiro/LANCAMENTOS-EMPRESA.md (A receber) e lança
--                o movimento (§4 ou Receitas/Despesas) com a marca "pelo sistema, a confirmar pelo extrato".
--   classificar  Lançamentos "a conciliar". ref = o id do lançamento (o gmail id da §6); valor = nulo;
--                nota = JSON { conta: pessoal|empresa, categoria, contraparte, regra: true|false, ... }. A ponte tira a linha da §6
--                (riscada, com o porquê), lança onde ele disse e, com regra, grava contraparte e categoria em
--                45-financeiro/extratos/CLASSIFICACAO.md para os próximos movimentos do mesmo nome no extrato.
-- Sem este arquivo, a restrição do alvo recusa (código 23514); o Caixa diz "Registrar pela tela ainda não está ligado no banco"
-- e esconde os botões na sessão. A função é a do 022-acao-novo-marco.sql com o alvo novo; as permissões do 008-acoes.sql continuam
-- valendo (create or replace mantém o grant).

alter table public.painel_acoes drop constraint if exists painel_acoes_alvo_check;
alter table public.painel_acoes add constraint painel_acoes_alvo_check
  check (alvo in ('marco', 'proximo', 'task', 'conta', 'prospect', 'financeiro'));

alter table public.painel_acoes drop constraint if exists painel_acoes_acao_check;
alter table public.painel_acoes add constraint painel_acoes_acao_check
  check (acao in ('feito', 'descartar', 'nova_data', 'nota', 'fase', 'aceite', 'etapa', 'reabrir', 'proximo', 'novo_marco', 'baixa', 'classificar'));

create or replace function public.registrar_acao(p_alvo text, p_conta text, p_ref text, p_prazo date, p_acao text,
                                                 p_valor text default null, p_nota text default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r public.painel_acoes;
        j jsonb;
begin
  if not public.financas_pode_ler() then
    raise exception 'sem permissão' using errcode = '42501';
  end if;
  if p_acao in ('nova_data', 'aceite', 'proximo', 'novo_marco', 'baixa') and (p_valor is null or p_valor !~ '^\d{4}-\d{2}-\d{2}$') then
    raise exception 'data inválida' using errcode = '22007';
  end if;
  if p_acao = 'fase' and p_valor not in ('prospecto', 'proposta', 'fundar', 'construir', 'operar', 'pausada', 'encerrada', 'arquivada') then
    raise exception 'fase inválida' using errcode = '22023';
  end if;
  if p_acao = 'etapa' and p_valor not in ('contato', 'g0', 'ancoras', 'proposta', 'aceite', 'perdido') then
    raise exception 'etapa inválida' using errcode = '22023';
  end if;
  if p_acao in ('aceite', 'etapa', 'proximo') and p_alvo <> 'prospect' then
    raise exception 'aceite, etapa e próximo passo são só de prospect' using errcode = '22023';
  end if;
  if p_acao = 'reabrir' and (p_alvo <> 'task' or coalesce(trim(p_ref), '') = '') then
    raise exception 'tentar de novo é só de tarefa' using errcode = '22023';
  end if;
  if p_acao in ('nota', 'proximo', 'novo_marco', 'baixa', 'classificar') and coalesce(trim(p_nota), '') = '' then
    raise exception 'nota vazia' using errcode = '22023';
  end if;
  if p_acao = 'novo_marco' then
    if p_alvo <> 'conta' or coalesce(trim(p_conta), '') = '' then
      raise exception 'prazo novo é só de conta' using errcode = '22023';
    end if;
    begin
      j := p_nota::jsonb;
    exception when others then
      raise exception 'prazo novo sem o JSON da nota' using errcode = '22023';
    end;
    if coalesce(trim(j ->> 'o_que'), '') = '' or length(j ->> 'o_que') > 300 then
      raise exception 'prazo novo sem o que fazer (ou com mais de 300 caracteres)' using errcode = '22023';
    end if;
  end if;
  -- 023: o dinheiro. Só registra o que o operador declarou; quem escreve no .md é a ponte
  if (p_alvo = 'financeiro') <> (p_acao in ('baixa', 'classificar')) then
    raise exception 'baixa e classificar são só do Caixa (alvo financeiro), e o Caixa só tem essas duas' using errcode = '22023';
  end if;
  if p_alvo = 'financeiro' then
    if coalesce(trim(p_ref), '') = '' then
      raise exception 'sem o id da conta ou do lançamento' using errcode = '22023';
    end if;
    begin
      j := p_nota::jsonb;
    exception when others then
      raise exception 'sem o JSON da nota' using errcode = '22023';
    end;
    if p_acao = 'baixa' then
      if coalesce(j ->> 'tipo', '') not in ('pagar', 'receber') then
        raise exception 'baixa sem o tipo (pagar ou receber)' using errcode = '22023';
      end if;
      if coalesce(j ->> 'valor', '') !~ '^\d+(\.\d{1,2})?$' then
        raise exception 'baixa com valor inválido' using errcode = '22023';
      end if;
      if (j ->> 'valor')::numeric <= 0 then
        raise exception 'baixa com valor zero' using errcode = '22023';
      end if;
    else
      if coalesce(j ->> 'conta', '') not in ('pessoal', 'empresa') then
        raise exception 'classificar sem a conta (pessoal ou empresa)' using errcode = '22023';
      end if;
      if coalesce(trim(j ->> 'categoria'), '') = '' or length(j ->> 'categoria') > 80 then
        raise exception 'classificar sem a categoria (ou com mais de 80 caracteres)' using errcode = '22023';
      end if;
    end if;
  end if;
  -- a ação nova sobre o mesmo alvo substitui a que ainda não foi para o repo
  delete from public.painel_acoes where aplicado_em is null and alvo = p_alvo and coalesce(conta, '') = coalesce(p_conta, '')
    and coalesce(ref, '') = coalesce(p_ref, '') and prazo is not distinct from p_prazo;
  insert into public.painel_acoes (alvo, conta, ref, prazo, acao, valor, nota, criado_por)
    values (p_alvo, p_conta, p_ref, p_prazo, p_acao, nullif(trim(p_valor), ''), nullif(trim(p_nota), ''), auth.jwt() ->> 'email')
    returning * into r;
  return to_jsonb(r);
end $$;

-- conferência (a primeira deve listar financeiro; a segunda, reabrir, proximo, novo_marco, baixa e classificar):
-- select pg_get_constraintdef(oid) from pg_constraint where conname = 'painel_acoes_alvo_check';
-- select pg_get_constraintdef(oid) from pg_constraint where conname = 'painel_acoes_acao_check';
