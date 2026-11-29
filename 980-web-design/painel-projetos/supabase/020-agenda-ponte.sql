-- Agenda pela ponte no Apps Script (16/11/2026). Rodar uma vez, depois do 019.
alter table financas_privado.agenda_google
  add column if not exists modo text check (modo in ('ponte', 'servico', 'oauth')),
  add column if not exists ponte_url text,
  add column if not exists ponte_segredo text,
  add column if not exists sa_email text,
  add column if not exists sa_chave text,
  add column if not exists calendario text;

create or replace function public.agenda_cred_gravar(p jsonb) returns void
language plpgsql security definer set search_path = '' as $$
begin
  insert into financas_privado.agenda_google (id) values (1) on conflict (id) do nothing;
  update financas_privado.agenda_google set
    client_id     = coalesce(p ->> 'client_id', client_id),
    client_secret = coalesce(p ->> 'client_secret', client_secret),
    refresh_token = case when p ? 'refresh_token' then p ->> 'refresh_token' else refresh_token end,
    conta_email   = case when p ? 'conta_email'   then p ->> 'conta_email'   else conta_email end,
    modo          = case when p ? 'modo'          then p ->> 'modo'          else modo end,
    ponte_url     = case when p ? 'ponte_url'     then p ->> 'ponte_url'     else ponte_url end,
    ponte_segredo = case when p ? 'ponte_segredo' then p ->> 'ponte_segredo' else ponte_segredo end,
    sa_email      = case when p ? 'sa_email'      then p ->> 'sa_email'      else sa_email end,
    sa_chave      = case when p ? 'sa_chave'      then p ->> 'sa_chave'      else sa_chave end,
    calendario    = case when p ? 'calendario'    then p ->> 'calendario'    else calendario end,
    atualizado_em = now()
  where id = 1;
end $$;
revoke all on function public.agenda_cred_gravar(jsonb) from public, anon, authenticated;
grant execute on function public.agenda_cred_gravar(jsonb) to service_role;
