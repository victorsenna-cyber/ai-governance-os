-- 016-leads.sql · os leads da página de vendas caem no painel do sistema (aba Leads, o CRM)
-- Pedido do operador: o formulário da página entrega os dados do cadastro direto no painel, com uma aba de CRM
-- para acompanhar cada pessoa.
--
-- Padrão da casa (007, 008, 011): tabela com RLS, só leitura para o leitor logado (financas_pode_ler), zero policy de
-- escrita, escrita só por função security definer. Novidade: a primeira função com grant ao visitante anônimo
-- (registrar_lead), por isso ela valida tudo: campos, tamanhos, consentimento LGPD, campo-isca contra robô, limite por
-- origem (hash do IP, nunca o IP) e teto global por hora. Rodar no SQL Editor do projeto Supabase do painel.

create table if not exists public.leads (
  id              uuid primary key default gen_random_uuid(),
  criado_em       timestamptz not null default now(),
  nome            text not null,
  whatsapp        text not null,
  email           text,
  empresa         text,
  atividade       text,
  time_tamanho    text,
  faturamento     text,
  ias             text,
  trava           text,
  como_conheceu   text,
  consentimento   boolean not null default false,
  consentimento_texto text,
  utm             jsonb not null default '{}'::jsonb,
  pagina          text,
  referrer        text,
  origem_hash     text,
  etapa           text not null default 'novo'
                  check (etapa in ('novo','contato','conversa','proposta','ganho','perdido','descartado')),
  notas           jsonb not null default '[]'::jsonb,   -- [{ "em": timestamptz, "texto": "..." }]
  proximo_passo   text,
  proximo_prazo   date,
  atualizado_em   timestamptz not null default now(),
  avisado_em      timestamptz                            -- o servidor marca quando avisou o operador
);

create index if not exists leads_criado_idx on public.leads (criado_em desc);
create index if not exists leads_origem_idx on public.leads (origem_hash, criado_em desc);
create index if not exists leads_whats_idx  on public.leads (whatsapp, criado_em desc);

alter table public.leads enable row level security;
revoke all on public.leads from anon, authenticated;
grant select on public.leads to authenticated;
drop policy if exists leads_leitura on public.leads;
create policy leads_leitura on public.leads for select to authenticated using ((select public.financas_pode_ler()));

-- ── o formulário público grava por aqui ─────────────────────────────────────────────
create or replace function public.registrar_lead(dados jsonb)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_nome   text := btrim(coalesce(dados->>'nome', ''));
  v_whats  text := regexp_replace(coalesce(dados->>'whatsapp', ''), '\D', '', 'g');
  v_email  text := lower(btrim(coalesce(dados->>'email', '')));
  v_ip     text := coalesce(split_part(coalesce(current_setting('request.headers', true)::json->>'x-forwarded-for', ''), ',', 1), '');
  v_hash   text := encode(pg_catalog.sha256(convert_to('continuum-lead:' || btrim(v_ip), 'UTF8')), 'hex');
  v_cons   boolean := coalesce((dados->>'consentimento')::boolean, false);
  v_n      int;
begin
  -- campo-isca: gente não vê o campo "site"; robô preenche. Responde como sucesso e não grava.
  if btrim(coalesce(dados->>'site', '')) <> '' then
    return jsonb_build_object('ok', true);
  end if;

  if length(v_nome) < 2 or length(v_nome) > 120 then
    return jsonb_build_object('ok', false, 'erro', 'nome');
  end if;
  if length(v_whats) < 10 or length(v_whats) > 15 then
    return jsonb_build_object('ok', false, 'erro', 'whatsapp');
  end if;
  if v_email <> '' and (length(v_email) > 160 or v_email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$') then
    return jsonb_build_object('ok', false, 'erro', 'email');
  end if;
  if not v_cons then
    return jsonb_build_object('ok', false, 'erro', 'consentimento');
  end if;

  -- limite por origem: 3 cadastros a cada 10 minutos
  select count(*) into v_n from public.leads where origem_hash = v_hash and criado_em > now() - interval '10 minutes';
  if v_n >= 3 then
    return jsonb_build_object('ok', false, 'erro', 'limite');
  end if;
  -- teto global: 60 por hora (acima disso é ataque, não interesse)
  select count(*) into v_n from public.leads where criado_em > now() - interval '1 hour';
  if v_n >= 60 then
    return jsonb_build_object('ok', false, 'erro', 'limite');
  end if;
  -- mesmo WhatsApp nas últimas 24 h: não duplica, responde sucesso
  if exists (select 1 from public.leads where whatsapp = v_whats and criado_em > now() - interval '24 hours') then
    return jsonb_build_object('ok', true);
  end if;

  insert into public.leads (nome, whatsapp, email, empresa, atividade, time_tamanho, faturamento, ias, trava, como_conheceu,
                            consentimento, consentimento_texto, utm, pagina, referrer, origem_hash)
  values (
    v_nome, v_whats, nullif(v_email, ''),
    left(nullif(btrim(coalesce(dados->>'empresa', '')), ''), 160),
    left(nullif(btrim(coalesce(dados->>'atividade', '')), ''), 300),
    left(nullif(btrim(coalesce(dados->>'time_tamanho', '')), ''), 40),
    left(nullif(btrim(coalesce(dados->>'faturamento', '')), ''), 60),
    left(nullif(btrim(coalesce(dados->>'ias', '')), ''), 300),
    left(nullif(btrim(coalesce(dados->>'trava', '')), ''), 1000),
    left(nullif(btrim(coalesce(dados->>'como_conheceu', '')), ''), 120),
    true,
    left(coalesce(dados->>'consentimento_texto', ''), 600),
    case when jsonb_typeof(dados->'utm') = 'object' then dados->'utm' else '{}'::jsonb end,
    left(coalesce(dados->>'pagina', ''), 300),
    left(coalesce(dados->>'referrer', ''), 300),
    v_hash
  );
  return jsonb_build_object('ok', true);
end;
$$;

revoke all on function public.registrar_lead(jsonb) from public;
grant execute on function public.registrar_lead(jsonb) to anon, authenticated;

-- ── o CRM: o operador move a etapa, anota, marca o próximo passo ──────────────────────
create or replace function public.lead_atualizar(p_id uuid, p_etapa text default null, p_nota text default null,
                                                 p_proximo text default null, p_prazo date default null)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
begin
  if not public.financas_pode_ler() then
    raise exception 'sem acesso';
  end if;
  if p_etapa is not null and p_etapa not in ('novo','contato','conversa','proposta','ganho','perdido','descartado') then
    raise exception 'etapa inválida';
  end if;
  update public.leads set
    etapa         = coalesce(p_etapa, etapa),
    notas         = case when nullif(btrim(coalesce(p_nota, '')), '') is null then notas
                         else notas || jsonb_build_array(jsonb_build_object('em', now(), 'texto', left(btrim(p_nota), 4000))) end,
    proximo_passo = case when p_proximo is null then proximo_passo else nullif(btrim(p_proximo), '') end,
    proximo_prazo = coalesce(p_prazo, proximo_prazo),
    atualizado_em = now()
  where id = p_id;
  if not found then raise exception 'lead não encontrado'; end if;
  return jsonb_build_object('ok', true);
end;
$$;

revoke all on function public.lead_atualizar(uuid, text, text, text, date) from public;
grant execute on function public.lead_atualizar(uuid, text, text, text, date) to authenticated;

alter table financas_privado.config add column if not exists leads_token_sha256 text;

-- ── o servidor avisa o operador de lead novo (mesmo molde de decisoes_pendentes: token próprio, hash em financas_privado.config)
create or replace function public.leads_pendentes(p_token text)
returns setof public.leads
language plpgsql
security definer
set search_path = ''
as $$
begin
  if encode(sha256(convert_to(coalesce(p_token, ''), 'UTF8')), 'hex') is distinct from (select leads_token_sha256 from financas_privado.config where id = 1) then
    raise exception 'token inválido';
  end if;
  return query select * from public.leads where avisado_em is null order by criado_em limit 50;
end;
$$;

create or replace function public.leads_marcar_avisado(p_token text, p_ids uuid[])
returns int
language plpgsql
security definer
set search_path = ''
as $$
declare v_n int;
begin
  if encode(sha256(convert_to(coalesce(p_token, ''), 'UTF8')), 'hex') is distinct from (select leads_token_sha256 from financas_privado.config where id = 1) then
    raise exception 'token inválido';
  end if;
  update public.leads set avisado_em = now() where id = any(p_ids) and avisado_em is null;
  get diagnostics v_n = row_count;
  return v_n;
end;
$$;

revoke all on function public.leads_pendentes(text) from public;
revoke all on function public.leads_marcar_avisado(text, uuid[]) from public;
grant execute on function public.leads_pendentes(text) to anon, authenticated;
grant execute on function public.leads_marcar_avisado(text, uuid[]) to anon, authenticated;
-- O token do aviso entra depois, quando o servidor ligar o aviso (mesma coluna-padrão do 007):
--   update financas_privado.config set leads_token_sha256 = encode(sha256('<token>'::bytea),'hex') where id = 1;
