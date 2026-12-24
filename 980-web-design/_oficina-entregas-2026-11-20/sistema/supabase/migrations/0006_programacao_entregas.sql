begin;

alter table ops.entrega
  add column if not exists cliente_id bigint references com.cliente (id),
  add column if not exists cidade text,
  add column if not exists veiculo text,
  add column if not exists modo text not null default 'entrega' check (modo in ('entrega','retirada')),
  add column if not exists montagem boolean not null default false,
  add column if not exists observacao text,
  add column if not exists desfecho text check (desfecho in ('entregue_montado','descarregado','retirado')),
  add column if not exists criado_por text,
  add column if not exists criado_em timestamptz not null default now();

grant insert, update, delete on ops.entrega to service_role;
commit;

-- Para desfazer:
-- begin;
-- revoke insert, update, delete on ops.entrega from service_role;
-- alter table ops.entrega drop column cliente_id, drop column cidade, drop column veiculo,
--   drop column modo, drop column montagem, drop column observacao, drop column desfecho,
--   drop column criado_por, drop column criado_em;
-- commit;
