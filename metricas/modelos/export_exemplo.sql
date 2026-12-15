-- export_exemplo.sql — modelo da skill /metricas (vai para sql/gold/export/kpis.sql, gera kpis_<periodo>.json).
-- Origem: padrão de C:\Dashboard_Lakehouse\sql\gold\export\kpis_filtrados.sql e departamentos.sql (commit 6a3b3c8),
-- decisões G31, G34.
-- O que adaptar: nomes do contrato, casas de cada coluna (as do dicionário / do painel publicado) e a ordem.
--
-- SÓ renomeia (para os nomes do contrato), arredonda e ordena. NENHUMA conta: nada de sum/count/avg nem divisão
-- (há teste). Se o consumidor precisa de um número novo, ele nasce na gold, com macro, e é exportado daqui.
-- Arquivo por período: o build da exportação faz SET VARIABLE periodo = '<p>' antes de rodar.
-- Ordem: a do contrato. Se o painel antigo ordenava pelo valor ARREDONDADO, ordene pelo apelido arredondado
-- (faturamento), não pela coluna cheia: empates no arredondado mudam a ordem e a conferência acusa.
SELECT
    k.category AS categoria,
    k.orders AS pedidos,
    ROUND(k.revenue, 2) AS faturamento,
    ROUND(k.avg_ticket, 2) AS ticket_medio,
    ROUND(k.items_per_order, 4) AS itens_por_pedido,
    ROUND(k.revenue_growth, 4) AS faturamento_variacao_pct,
    ROUND(k.revenue_share, 4) AS participacao_pct,
    k.small_sample AS amostra_pequena
FROM kpi_period k
WHERE k.period = getvariable('periodo')
ORDER BY k.category <> 'todos', faturamento DESC, categoria
