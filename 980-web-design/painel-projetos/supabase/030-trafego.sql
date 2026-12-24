begin;

alter table financas_privado.config add column if not exists trafego_token_sha256 text;

create table if not exists public.trafego_diario (
  conta_id text not null,
  conta_nome text not null,
  nivel text not null check (nivel in ('campanha','conjunto','anuncio')),
  entidade_id text not null,
  entidade_nome text,
  campanha_id text not null,
  campanha_nome text,
  conjunto_id text,
  dia date not null,
  gasto numeric(12,2),
  impressoes int,
  alcance int,
  cliques_link int,
  ctr numeric(7,4),
  cpm numeric(12,2),
  resultado_tipo text,
  resultados int,
  custo_resultado numeric(12,2),
  conversas int,
  seguidores int,
  visitas_perfil int,
  atualizado_em timestamptz not null default now(),
  primary key (conta_id, nivel, entidade_id, dia)
);
alter table public.trafego_diario enable row level security;
revoke all on public.trafego_diario from public, anon, authenticated;
grant select on public.trafego_diario to authenticated;
drop policy if exists trafego_leitura on public.trafego_diario;
create policy trafego_leitura on public.trafego_diario
  for select to authenticated using ((select public.financas_pode_ler()));

create table if not exists public.trafego_entidades (
  conta_id text not null,
  nivel text not null check (nivel in ('campanha','conjunto','anuncio')),
  entidade_id text not null,
  entidade_nome text,
  campanha_id text not null,
  conjunto_id text,
  status_efetivo text,
  objetivo text,
  otimizacao text,
  orcamento_diario numeric(12,2),
  criado_em timestamptz,
  miniatura_url text,
  atualizado_em timestamptz not null default now(),
  primary key (conta_id, nivel, entidade_id)
);
alter table public.trafego_entidades enable row level security;
revoke all on public.trafego_entidades from public, anon, authenticated;
grant select on public.trafego_entidades to authenticated;
drop policy if exists trafego_leitura on public.trafego_entidades;
create policy trafego_leitura on public.trafego_entidades
  for select to authenticated using ((select public.financas_pode_ler()));

create table if not exists public.trafego_coletas (
  id bigserial primary key,
  conta_id text not null,
  inicio timestamptz not null,
  fim timestamptz not null,
  linhas int not null,
  ok bool not null,
  erro text,
  unique (conta_id, inicio)
);
alter table public.trafego_coletas enable row level security;
revoke all on public.trafego_coletas from public, anon, authenticated;
grant select on public.trafego_coletas to authenticated;
drop policy if exists trafego_leitura on public.trafego_coletas;
create policy trafego_leitura on public.trafego_coletas
  for select to authenticated using ((select public.financas_pode_ler()));

create or replace function public.sincronizar_trafego(
  p_token text, p_conta jsonb, p_diario jsonb, p_entidades jsonb
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  conta text := p_conta->>'conta_id';
  inicio_rodada timestamptz := (p_conta->>'inicio')::timestamptz;
  sucesso boolean := (p_conta->>'ok')::boolean;
  linhas_diario int := 0;
  linhas_entidades int := 0;
begin
  if coalesce(p_token, '') = '' or encode(pg_catalog.sha256(convert_to(p_token, 'UTF8')), 'hex')
     is distinct from (select trafego_token_sha256 from financas_privado.config where id = 1) then
    raise exception 'token inválido' using errcode = '28000';
  end if;
  if jsonb_typeof(p_diario) is distinct from 'array'
     or jsonb_typeof(p_entidades) is distinct from 'array'
     or conta is null or conta !~ '^[0-9]+$' or sucesso is null then
    raise exception 'rodada inválida';
  end if;
  if exists (select 1 from jsonb_array_elements(p_diario || p_entidades) as r
             where r->>'conta_id' is distinct from conta) then
    raise exception 'conta divergente';
  end if;
  if sucesso then
    insert into public.trafego_diario (conta_id, conta_nome, nivel, entidade_id, entidade_nome, campanha_id, campanha_nome, conjunto_id, dia, gasto, impressoes, alcance, cliques_link, ctr, cpm, resultado_tipo, resultados, custo_resultado, conversas, seguidores, visitas_perfil, atualizado_em)
    select r.conta_id, r.conta_nome, r.nivel, r.entidade_id, r.entidade_nome, r.campanha_id, r.campanha_nome, r.conjunto_id, r.dia, r.gasto, r.impressoes, r.alcance, r.cliques_link, r.ctr, r.cpm, r.resultado_tipo, r.resultados, r.custo_resultado, r.conversas, r.seguidores, r.visitas_perfil, inicio_rodada
      from jsonb_populate_recordset(null::public.trafego_diario, p_diario) as r
    on conflict (conta_id, nivel, entidade_id, dia) do update set
      conta_nome = excluded.conta_nome,
      entidade_nome = excluded.entidade_nome,
      campanha_id = excluded.campanha_id,
      campanha_nome = excluded.campanha_nome,
      conjunto_id = excluded.conjunto_id,
      gasto = excluded.gasto,
      impressoes = excluded.impressoes,
      alcance = excluded.alcance,
      cliques_link = excluded.cliques_link,
      ctr = excluded.ctr,
      cpm = excluded.cpm,
      resultado_tipo = excluded.resultado_tipo,
      resultados = excluded.resultados,
      custo_resultado = excluded.custo_resultado,
      conversas = excluded.conversas,
      seguidores = excluded.seguidores,
      visitas_perfil = excluded.visitas_perfil,
      atualizado_em = excluded.atualizado_em
    where public.trafego_diario.atualizado_em <= excluded.atualizado_em;
    get diagnostics linhas_diario = row_count;
    insert into public.trafego_entidades (conta_id, nivel, entidade_id, entidade_nome, campanha_id, conjunto_id, status_efetivo, objetivo, otimizacao, orcamento_diario, criado_em, miniatura_url, atualizado_em)
    select r.conta_id, r.nivel, r.entidade_id, r.entidade_nome, r.campanha_id, r.conjunto_id, r.status_efetivo, r.objetivo, r.otimizacao, r.orcamento_diario, r.criado_em, r.miniatura_url, inicio_rodada
      from jsonb_populate_recordset(null::public.trafego_entidades, p_entidades) as r
    on conflict (conta_id, nivel, entidade_id) do update set
      entidade_nome = excluded.entidade_nome,
      campanha_id = excluded.campanha_id,
      conjunto_id = excluded.conjunto_id,
      status_efetivo = excluded.status_efetivo,
      objetivo = excluded.objetivo,
      otimizacao = excluded.otimizacao,
      orcamento_diario = excluded.orcamento_diario,
      criado_em = excluded.criado_em,
      miniatura_url = excluded.miniatura_url,
      atualizado_em = excluded.atualizado_em
    where public.trafego_entidades.atualizado_em <= excluded.atualizado_em;
    get diagnostics linhas_entidades = row_count;
  end if;
  insert into public.trafego_coletas (conta_id, inicio, fim, linhas, ok, erro)
    values (conta, inicio_rodada, (p_conta->>'fim')::timestamptz, linhas_diario + linhas_entidades,
            sucesso, p_conta->>'erro')
    on conflict (conta_id, inicio) do update set
      fim = excluded.fim, linhas = excluded.linhas, ok = excluded.ok, erro = excluded.erro
    where not public.trafego_coletas.ok;
  return (select jsonb_build_object('ok', c.ok, 'linhas', c.linhas)
          from public.trafego_coletas c where c.conta_id = conta and c.inicio = inicio_rodada);
end;
$$;
revoke all on function public.sincronizar_trafego(text,jsonb,jsonb,jsonb) from public;
grant execute on function public.sincronizar_trafego(text,jsonb,jsonb,jsonb) to anon, authenticated;
commit;
