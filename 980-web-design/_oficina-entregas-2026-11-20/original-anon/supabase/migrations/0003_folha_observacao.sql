-- =====================================================================
-- 0003_folha_observacao.sql · Fabricaxé Pré-Moldados · observação de pagamento para a folha
-- Continuum AI Systems, 16/11/2026. Pedido do Donox na call de 13/11/2026 [20:28:06–20:28:38]:
--   "Eu pago para os funcionários, às vezes um por fora… Era interessante que pudesse um
--    comando meu… colocar não como exterior na folha, mas como observação. Para quando o
--    Max, a Pessoadx e a contabilidade ver isso… Isso vai na folha. Isso não vai na folha."
--
-- O que é: o Donox anota um pagamento feito fora da folha (pessoa, valor, motivo, mês).
-- Entra "a classificar". Quem fecha a folha (Max, Pessoadx) marca: vai na folha · não vai na
-- folha · pago em dinheiro, e leva à contabilidade. Aparece no quadro "Folha do mês" da tela Hoje.
--
-- Regras que este arquivo materializa:
--   * o valor e o nome moram só aqui, no banco; nunca no repositório (regra 6 do CLAUDE.md);
--   * quem VÊ: dono, gestão e financeiro (Donox, Max, Pessoadx). Vendas, operação e a IA da
--     nuvem não veem;
--   * quem ESCREVE é o servidor (portal.py, com a chave de serviço), como no resto do banco.
--     O portal decide quem anota (só o dono) e quem classifica (dono, gestão, financeiro, fora
--     do nível "só leitura"). As funções de escrita só a chave de serviço executa;
--   * o quadro lê pela função folha_obs_listar com o login da pessoa: o banco filtra (RLS).
--
-- Desfazer (sem perda de outra tabela):
--   drop function public.folha_obs_listar(date), public.folha_obs_anotar(date,text,numeric,text,text,text),
--     public.folha_obs_classificar(uuid,text,text,text), public.folha_obs_apagar(uuid);
--   drop table ops.folha_observacao;
-- =====================================================================

create table if not exists ops.folha_observacao (
  id               uuid primary key default gen_random_uuid(),
  mes              date not null check (mes = date_trunc('month', mes)::date),   -- mês da folha (dia 1)
  pessoa_id        uuid references nucleo.pessoa (id),                          -- quando a equipe estiver cadastrada
  pessoa_nome      text not null check (length(btrim(pessoa_nome)) between 1 and 80),
  valor            numeric(12,2) check (valor is null or (valor > 0 and valor <= 1000000)),
  motivo           text not null check (length(btrim(motivo)) between 1 and 300),
  situacao         text not null default 'a_classificar'
                   check (situacao in ('a_classificar','vai_na_folha','nao_vai_na_folha','pago_em_dinheiro')),
  nota             text check (nota is null or length(nota) <= 300),
  anotado_por      text not null,
  anotado_em       timestamptz not null default now(),
  origem           text not null default 'tela' check (origem in ('tela','ia')),
  classificado_por text,
  classificado_em  timestamptz
);
create index if not exists folha_observacao_mes on ops.folha_observacao (mes, situacao);

alter table ops.folha_observacao enable row level security;
drop policy if exists ver on ops.folha_observacao;
create policy ver on ops.folha_observacao for select
  using (nucleo.papel() in ('dono','gestao','financeiro'));

grant usage on schema ops to service_role;
revoke all on ops.folha_observacao from public, anon, authenticated;
grant select on ops.folha_observacao to authenticated;
grant select, insert, update, delete on ops.folha_observacao to service_role;

-- Leitura do quadro, com o login da pessoa (security invoker: vale a RLS acima).
-- Traz o que está a classificar de qualquer mês + tudo do mês pedido.
create or replace function public.folha_obs_listar(p_mes date default null)
returns table (id uuid, mes date, pessoa_nome text, valor numeric, motivo text, situacao text,
               nota text, anotado_por text, anotado_em timestamptz, origem text,
               classificado_por text, classificado_em timestamptz)
language sql stable security invoker set search_path = '' as $$
  select o.id, o.mes, o.pessoa_nome, o.valor, o.motivo, o.situacao, o.nota, o.anotado_por,
         o.anotado_em, o.origem, o.classificado_por, o.classificado_em
  from ops.folha_observacao o
  where o.situacao = 'a_classificar'
     or o.mes = date_trunc('month', coalesce(p_mes, current_date))::date
  order by (o.situacao <> 'a_classificar'), o.mes desc, o.anotado_em desc
  limit 200
$$;
revoke all on function public.folha_obs_listar(date) from public, anon;
grant execute on function public.folha_obs_listar(date) to authenticated, service_role;

-- Escrita: só o servidor (chave de serviço). O portal confere quem pediu antes de chamar.
create or replace function public.folha_obs_anotar(p_mes date, p_pessoa text, p_valor numeric,
                                                   p_motivo text, p_por text, p_origem text default 'tela')
returns uuid language sql volatile security invoker set search_path = '' as $$
  insert into ops.folha_observacao (mes, pessoa_nome, valor, motivo, anotado_por, origem)
  values (date_trunc('month', p_mes)::date, btrim(p_pessoa), p_valor, btrim(p_motivo), p_por, p_origem)
  returning id
$$;

create or replace function public.folha_obs_classificar(p_id uuid, p_situacao text, p_nota text, p_por text)
returns integer language plpgsql volatile security invoker set search_path = '' as $$
declare n integer;
begin
  update ops.folha_observacao
     set situacao = p_situacao,
         nota = nullif(btrim(coalesce(p_nota, '')), ''),
         classificado_por = case when p_situacao = 'a_classificar' then null else p_por end,
         classificado_em  = case when p_situacao = 'a_classificar' then null else now() end
   where id = p_id;
  get diagnostics n = row_count;
  return n;
end $$;

-- O dono desfaz uma anotação sua enquanto ninguém classificou (anotou errado).
create or replace function public.folha_obs_apagar(p_id uuid)
returns integer language plpgsql volatile security invoker set search_path = '' as $$
declare n integer;
begin
  delete from ops.folha_observacao where id = p_id and situacao = 'a_classificar';
  get diagnostics n = row_count;
  return n;
end $$;

revoke all on function public.folha_obs_anotar(date,text,numeric,text,text,text) from public, anon, authenticated;
revoke all on function public.folha_obs_classificar(uuid,text,text,text) from public, anon, authenticated;
revoke all on function public.folha_obs_apagar(uuid) from public, anon, authenticated;
grant execute on function public.folha_obs_anotar(date,text,numeric,text,text,text) to service_role;
grant execute on function public.folha_obs_classificar(uuid,text,text,text) to service_role;
grant execute on function public.folha_obs_apagar(uuid) to service_role;
