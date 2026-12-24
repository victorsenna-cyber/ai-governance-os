-- Rode com a conexão administrativa do mesmo banco usado pelo portal.
-- A saída 1 ou 0 define QXFABE_0009 no próximo início do processo.
select case when
    pg_catalog.to_regclass('ops.ultimas_ingestoes') is not null
    and pg_catalog.to_regclass('ops.entrega_portal') is not null
    and pg_catalog.to_regclass('ops.crm_checkpoint') is not null
    and pg_catalog.to_regclass('fin.r3_v_receber_aging') is not null
    and pg_catalog.to_regclass('fin.r3_v_pagar_30d') is not null
    and pg_catalog.to_regclass('fin.r3_lancamento') is not null
    and (
        select count(*)
        from information_schema.columns
        where table_schema = 'ops'
          and table_name in ('entrega', 'entrega_portal')
          and (column_name, data_type) in (
              ('marcada_em', 'timestamp with time zone'),
              ('marcada_por', 'text'),
              ('status_anterior', 'text')
          )
    ) = 6
    and exists (
        select 1
        from pg_catalog.pg_proc p
        join pg_catalog.pg_namespace n on n.oid = p.pronamespace
        where n.nspname = 'public'
          and p.proname = 'marcar_carga'
          and p.prokind = 'f'
          and pg_catalog.oidvectortypes(p.proargtypes) = 'bigint, boolean, text'
    )
then '1' else '0' end as "QXFABE_0009";
