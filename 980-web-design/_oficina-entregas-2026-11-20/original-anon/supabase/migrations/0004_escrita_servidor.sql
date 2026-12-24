-- =====================================================================
-- 0004_escrita_servidor.sql · Fabricaxé Pré-Moldados · o servidor passa a poder gravar
-- Continuum AI Systems, 16/11/2026.
--
-- Por quê: a 0001 deu leitura ao usuário logado (authenticated) e deixou a escrita para
-- "o servidor, com a chave de serviço". Só que a chave de serviço (service_role) não tinha
-- uso dos schemas com/fin/nucleo nem permissão nas tabelas: o leitor da planilha (R6) não
-- conseguiria gravar ops.ingestao e a ponte do CRM não conseguiria gravar com.*.
-- Conferido no banco em 16/11/2026: service_role só tinha uso de ops (dado pela 0003) e só
-- em ops.folha_observacao.
--
-- O que muda: só permissão. Nenhuma tabela, coluna, política de RLS ou dado.
--   * usuário logado continua só lendo (nada aqui é para authenticated);
--   * a chave de serviço grava o que as rotinas R6 precisam: com.cliente, com.oportunidade
--     (ponte do CRM, vps/leitores/crm_twenty.py), com.venda (leitor do ERP, quando vier) e
--     ops.ingestao (todo leitor registra a leitura).
--
-- Desfazer:
--   revoke insert, update, delete on com.cliente, com.oportunidade, com.venda from service_role;
--   revoke select, insert on ops.ingestao from service_role;
--   revoke select on com.cliente, com.oportunidade, com.venda from service_role;
--   revoke usage on schema com from service_role;
-- =====================================================================

grant usage on schema com, ops to service_role;

grant select, insert, update, delete on com.cliente, com.oportunidade, com.venda to service_role;
grant select, insert on ops.ingestao to service_role;

-- as colunas id são "generated always as identity": o insert usa a sequência
grant usage, select on all sequences in schema com to service_role;
grant usage, select on all sequences in schema ops to service_role;
