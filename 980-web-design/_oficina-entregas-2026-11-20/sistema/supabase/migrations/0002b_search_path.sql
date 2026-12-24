-- =====================================================================
-- 0002b_search_path.sql · Fabricaxé Pré-Moldados
-- Continuum AI Systems, 11/11/2026.
--
-- Fixa o search_path das funções de papel e nível (aviso 0011 do linter de
-- segurança do Supabase: "Function Search Path Mutable"). As funções já
-- qualificam tudo pelo schema; com search_path vazio ninguém troca o que
-- elas leem criando um objeto homônimo em outro schema.
-- Aplicada no projeto "fabricax" (São Paulo) logo depois da 0002.
-- =====================================================================

alter function nucleo.papel()            set search_path = '';
alter function nucleo.eh_dono()          set search_path = '';
alter function nucleo.nivel()            set search_path = '';
alter function nucleo.setores()          set search_path = '';
alter function nucleo.tem_setor(text)    set search_path = '';
