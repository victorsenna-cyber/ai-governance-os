-- "+ prazo": criar prazo novo pela tela.
-- Rodar uma vez no SQL Editor do projeto Supabase do painel, depois do 021-acao-reabrir.sql.
--
-- O que muda: painel_acoes aceita a ação 'novo_marco' (só alvo 'conta'): valor = a data do prazo (AAAA-MM-DD); nota = JSON
-- { "o_que": texto, "dono": "<operador>" | "cliente" | "operação", "duro": true | false }; ref = um rótulo único por pedido
-- ("novo|<ms>"), para dois prazos novos seguidos na mesma conta não se substituírem. A ponte, pelo acoes_do_painel.py,
-- acrescenta a linha em `marcos:` do PAINEL.md da conta, no formato inline que o painel-projetos.py lê.
-- Sem este arquivo, a restrição recusa a ação; a página diz "Criar prazo pela tela ainda não está ligado no banco" e esconde
-- o "+ prazo" na sessão. A função é a do 021-acao-reabrir.sql com a ação nova; as permissões do 008-acoes.sql continuam
-- valendo (create or replace mantém o grant).

alter table public.painel_acoes drop constraint if exists painel_acoes_acao_check;
alter table public.painel_acoes add constraint painel_acoes_acao_check
  check (acao in ('feito', 'descartar', 'nova_data', 'nota', 'fase', 'aceite', 'etapa', 'reabrir', 'proximo', 'novo_marco'));

create or replace function public.registrar_acao(p_alvo text, p_conta text, p_ref text, p_prazo date, p_acao text,
                                                 p_valor text default null, p_nota text default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r public.painel_acoes;
        j jsonb;
begin
  if not public.financas_pode_ler() then
    raise exception 'sem permissão' using errcode = '42501';
  end if;
  if p_acao in ('nova_data', 'aceite', 'proximo', 'novo_marco') and (p_valor is null or p_valor !~ '^\d{4}-\d{2}-\d{2}$') then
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
  if p_acao in ('nota', 'proximo', 'novo_marco') and coalesce(trim(p_nota), '') = '' then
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
  -- a ação nova sobre o mesmo alvo substitui a que ainda não foi para o repo
  delete from public.painel_acoes where aplicado_em is null and alvo = p_alvo and coalesce(conta, '') = coalesce(p_conta, '')
    and coalesce(ref, '') = coalesce(p_ref, '') and prazo is not distinct from p_prazo;
  insert into public.painel_acoes (alvo, conta, ref, prazo, acao, valor, nota, criado_por)
    values (p_alvo, p_conta, p_ref, p_prazo, p_acao, nullif(trim(p_valor), ''), nullif(trim(p_nota), ''), auth.jwt() ->> 'email')
    returning * into r;
  return to_jsonb(r);
end $$;

-- conferência (deve listar novo_marco):
-- select pg_get_constraintdef(oid) from pg_constraint where conname = 'painel_acoes_acao_check';
