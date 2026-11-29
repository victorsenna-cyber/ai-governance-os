-- Cartão 011c. Requer o escritor de leads do 027.
-- A chave nova identifica instância + ID. O evento legado, se comprovado, é associado a uma única chave nova.
begin;

create or replace function public.conciliar_mensagem_canal_legada(p_token text, dados jsonb)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_jid    text := lower(btrim(coalesce(dados->>'jid', '')));
  v_alt    text := nullif(lower(btrim(coalesce(dados->>'jid_alt', '')), ''), '');
  v_chave  text := dados->>'chave';
  v_legada text := btrim(dados->>'chave_legada');
  v_trecho text := nullif(left(btrim(regexp_replace(coalesce(dados->>'texto', ''), '\s+', ' ', 'g')), 300), '');
  v_quando timestamptz;
  v_id     uuid;
begin
  if encode(pg_catalog.sha256(convert_to(coalesce(p_token, ''), 'UTF8')), 'hex')
     is distinct from (select leads_token_sha256 from financas_privado.config where id = 1) then
    raise exception 'token inválido' using errcode = '28000';
  end if;
  if v_jid !~ '^[0-9a-z._:-]+@(s\.whatsapp\.net|lid|c\.us)$'
     or (v_alt is not null and v_alt !~ '^[0-9a-z._:-]+@(s\.whatsapp\.net|lid|c\.us)$')
     or coalesce(v_chave, '') !~ '^m:[0-9a-f]{64}$'
     or coalesce(v_legada, '') !~ '^m:.{1,80}$' or v_legada = v_chave
     or (dados->>'evento') is distinct from 'mensagem' or (dados->>'de') is distinct from 'lead' then
    return jsonb_build_object('ok', false, 'erro', 'mensagem legada inválida');
  end if;
  v_quando := (dados->>'quando')::timestamptz;

  -- Segue a ordem de locks e o critério de identidade do escritor 027.
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtext('registrar_lead_canal:' || v_jid));
  select l.id into v_id from public.leads l
   where l.whatsapp_jid in (v_jid, v_alt) or l.whatsapp_jid_alt in (v_jid, v_alt)
   order by l.criado_em limit 1;
  if v_id is not null then
    -- Serializa também quando dois aliases válidos chegam ao mesmo cartão.
    perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtext('conciliar_mensagem_canal_legada:' || v_id::text));
    if exists (select 1 from public.lead_evento e where e.lead_id = v_id and e.chave = v_chave) then
      return jsonb_build_object('ok', true, 'id', v_id, 'novo', false, 'repetido', true);
    end if;
    update public.lead_evento e
       set dados = coalesce(e.dados, '{}'::jsonb) || jsonb_build_object('chave_por_instancia', v_chave)
     where e.lead_id = v_id and e.chave = v_legada and e.tipo = 'mensagem' and e.de = 'lead'
       and e.em = v_quando and e.trecho is not distinct from v_trecho
       and coalesce(e.dados->>'chave_por_instancia', v_chave) = v_chave;
    if found then
      return jsonb_build_object('ok', true, 'id', v_id, 'novo', false, 'repetido', true);
    end if;
  end if;
  return public.registrar_lead_canal(p_token, dados - 'chave_legada');
end;
$$;

revoke all on function public.conciliar_mensagem_canal_legada(text, jsonb) from public;
grant execute on function public.conciliar_mensagem_canal_legada(text, jsonb) to anon, authenticated;
commit;
