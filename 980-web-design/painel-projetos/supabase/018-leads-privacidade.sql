-- 018-leads-privacidade.sql · 15/11/2026 · o que a política de privacidade nova promete precisa existir no banco
-- (revisão do Fable sobre pagina/privacidade.html): (1) o código da origem não pode ser revertido por força bruta:
-- sha256 com um segredo aleatório guardado em financas_privado.config, no lugar do prefixo fixo do 016/017;
-- (2) a exclusão 12 meses depois do último contato sem contrato precisa de mecanismo: leads_expurgar() + agenda diária
-- (pg_cron, se o projeto tiver; senão a função fica e a task diária da casa a chama). Roda depois do 017.

alter table financas_privado.config add column if not exists leads_sal text;
update financas_privado.config
   set leads_sal = encode(pg_catalog.sha256(convert_to(gen_random_uuid()::text || clock_timestamp()::text || random()::text, 'UTF8')), 'hex')
 where id = 1 and leads_sal is null;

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
                            quem_escreve, teste_nao, politica_versao,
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

-- (2) exclusão: 12 meses sem movimento e sem contrato (etapa diferente de 'ganho'). Contrato fechado sai deste
-- automático: o dado segue a regra do contrato e do prazo legal (política, seção de guarda).
create or replace function public.leads_expurgar()
returns int
language plpgsql
security definer
set search_path = ''
as $$
declare v_n int;
begin
  delete from public.leads
   where etapa <> 'ganho'
     and greatest(criado_em, atualizado_em) < now() - interval '12 months';
  get diagnostics v_n = row_count;
  return v_n;
end;
$$;
revoke all on function public.leads_expurgar() from public, anon, authenticated;

do $$
begin
  if exists (select 1 from pg_extension where extname = 'pg_cron') then
    perform cron.schedule('leads-expurgo-diario', '30 6 * * *', 'select public.leads_expurgar();');
  else
    raise notice 'pg_cron ausente: a exclusão automática fica por conta da task diária (leads_expurgar)';
  end if;
end $$;

select (select extname from pg_extension where extname = 'pg_cron') as pg_cron,
       (select leads_sal is not null from financas_privado.config where id = 1) as sal_ok;
