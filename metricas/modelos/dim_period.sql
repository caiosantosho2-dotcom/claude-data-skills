-- dim_period.sql — modelo da skill /metricas (vai para sql/gold/metrics/dim_period.sql).
-- Origem: C:\Dashboard_Lakehouse\sql\gold\metrics\dim_period.sql (commit 6a3b3c8), decisões G1, G11, G27.
-- O que adaptar: a unidade do período (aqui, dias; no projeto de origem, semanas completas da dim_date) e a regra do
-- fim dos dados.
--
-- dim_period: um período do filtro global. Todos terminam no último dia com dado (no projeto de origem: a última
-- SEMANA COMPLETA, achada por uma coluna da dim_date, nunca por um número fixo). O período sem tamanho no config
-- (base) começa no primeiro dia e não tem ano anterior. Os períodos vêm do config como a tabela config_period
-- (period, position, days), registrada pelo build: nenhum número fica escrito aqui.
WITH fim AS (SELECT min(day) AS day_first, max(day) AS day_end FROM sales_item)
SELECT
    c.period,
    c.position,
    (CASE WHEN c.days IS NULL THEN f.day_first ELSE f.day_end - c.days + 1 END)::INTEGER AS day_start,
    f.day_end::INTEGER AS day_end,
    (CASE WHEN c.days IS NOT NULL THEN f.day_end - c.days + 1 - getvariable('offset_dias') END)::INTEGER AS prior_day_start,
    (CASE WHEN c.days IS NOT NULL THEN f.day_end - getvariable('offset_dias') END)::INTEGER AS prior_day_end
FROM config_period c
CROSS JOIN fim f
