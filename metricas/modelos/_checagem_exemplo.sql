-- _checagem_exemplo.sql — modelo da skill /metricas (vai para sql/gold/metrics/_check_kpi.sql).
-- Origem: padrão de C:\Dashboard_Lakehouse\sql\gold\metrics\_gap_check.sql (commit 6a3b3c8).
-- O que adaptar: as invariantes de negócio das métricas do projeto.
--
-- _check_kpi: tipo "checagem" em METRICAS. Devolve UMA LINHA POR PROBLEMA (texto); nenhuma linha = ok. Qualquer linha
-- para a gold com erro e nada mais é gravado. É uma conferência por outro caminho DENTRO do build:
--   * o faturamento do 'todos' tem de ser a soma das categorias (faturamento soma; ticket e pedidos distintos não);
--   * a participação das categorias soma 1 em cada período (com tolerância só de ponto flutuante).
SELECT 'kpi_period ' || t.period || ': todos = ' || t.revenue || ', soma das categorias = ' || s.revenue
FROM (SELECT period, revenue FROM kpi_period WHERE category = 'todos') t
JOIN (SELECT period, sum(revenue) AS revenue FROM kpi_period WHERE category <> 'todos' GROUP BY period) s
  ON s.period = t.period
WHERE t.revenue IS DISTINCT FROM s.revenue
UNION ALL
SELECT 'kpi_period ' || period || ': participações somam ' || sum(revenue_share)
FROM kpi_period
WHERE category <> 'todos'
GROUP BY period
HAVING abs(sum(revenue_share) - 1) > 1e-9
