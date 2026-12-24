-- 019-leads-pagina-origem.sql · 15/11/2026 · a segunda página (/assessoria/, foco no assistente no WhatsApp + Assessoria Estratégica)
-- grava no mesmo banco: pagina_origem separa as páginas no painel; extra guarda as respostas próprias de cada página
-- (assessoria: tipo_negocio, ja_vende, quem_cuida, anuncia, teste_pilares), limitado a 2 kB. Roda depois do 018.

alter table public.leads add column if not exists pagina_origem text;
alter table public.leads add column if not exists extra jsonb not null default '{}'::jsonb;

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
  v_sal    text := coalesce((select leads_sal from financas_privado.config where id = 1), '');
  v_hash   text := encode(pg_catalog.sha256(convert_to(v_sal || ':' || btrim(v_ip), 'UTF8')), 'hex');
  v_cons   boolean := coalesce((dados->>'consentimento')::boolean, false);
  v_teste  smallint := case when coalesce(dados->>'teste_nao', '') ~ '^[0-4]$' then (dados->>'teste_nao')::smallint else null end;
  v_n      int;
begin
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
  select count(*) into v_n from public.leads where origem_hash = v_hash and criado_em > now() - interval '10 minutes';
  if v_n >= 3 then
    return jsonb_build_object('ok', false, 'erro', 'limite');
  end if;
  select count(*) into v_n from public.leads where criado_em > now() - interval '1 hour';
  if v_n >= 60 then
    return jsonb_build_object('ok', false, 'erro', 'limite');
  end if;
  if exists (select 1 from public.leads where whatsapp = v_whats and criado_em > now() - interval '24 hours') then
    return jsonb_build_object('ok', true);
  end if;

  insert into public.leads (nome, whatsapp, email, empresa, atividade, time_tamanho, faturamento, ias, trava, como_conheceu,
                            quem_escreve, teste_nao, politica_versao, pagina_origem, extra,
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
    left(nullif(btrim(coalesce(dados->>'quem_escreve', '')), ''), 80),
    v_teste,
    left(nullif(btrim(coalesce(dados->>'politica_versao', '')), ''), 40),
    left(nullif(lower(btrim(coalesce(dados->>'pagina_origem', ''))), ''), 40),
    case when jsonb_typeof(dados->'extra') = 'object' and length((dados->'extra')::text) <= 2000 then dados->'extra' else '{}'::jsonb end,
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

select count(*) as leads, count(*) filter (where pagina_origem is null) as sem_origem from public.leads;
