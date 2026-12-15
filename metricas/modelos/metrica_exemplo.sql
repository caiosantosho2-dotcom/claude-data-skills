-- metrica_exemplo.sql — modelo da skill /metricas (vai para sql/gold/metrics/kpi_period.sql).
-- Origem: padrão de C:\Dashboard_Lakehouse\sql\gold\metrics\kpi_filtered.sql (commit 6a3b3c8), decisões G24, G25,
-- G27, G31.
-- O que adaptar: o grão, os recortes e as métricas do dicionário.
--
-- kpi_period: KPIs por período × categoria ('todos' ou uma). Grão: period, category (declarado em METRICAS).
-- Regras desta camada, visíveis aqui:
--   * nenhuma divisão escrita: ticket, itens por pedido, variação e participação vêm das macros de metricas.sql;
--   * sem arredondar e em fração (0-1): arredondar é da exportação;
--   * números de regra (offset do ano anterior, amostra mínima) vêm do config: getvariable(...);
--   * KPIs que NÃO somam (ticket, pedidos distintos) são calculados em cada recorte, nunca somados de recortes menores;
--   * sem ORDER BY: a ordem é da exportação.
WITH cut AS (
    SELECT p.period, 'current' AS cut, i.order_id, i.category, i.quantity, i.amount
    FROM dim_period p JOIN _item i ON i.day BETWEEN p.day_start AND p.day_end
    UNION ALL
    SELECT p.period, 'prior', i.order_id, i.category, i.quantity, i.amount
    FROM dim_period p JOIN _item i ON i.day BETWEEN p.prior_day_start AND p.prior_day_end
),
g AS (
    SELECT period, cut, 'todos' AS category,
           count(DISTINCT order_id) AS orders, sum(amount) AS revenue, sum(quantity) AS items
    FROM cut GROUP BY ALL
    UNION ALL
    SELECT period, cut, category, count(DISTINCT order_id), sum(amount), sum(quantity)
    FROM cut GROUP BY ALL
),
w AS (
    SELECT period, category,
           sum(orders) FILTER (WHERE cut = 'current') AS orders,
           sum(revenue) FILTER (WHERE cut = 'current') AS revenue,
           sum(items) FILTER (WHERE cut = 'current') AS items,
           sum(orders) FILTER (WHERE cut = 'prior') AS orders_prior_year,
           sum(revenue) FILTER (WHERE cut = 'prior') AS revenue_prior_year
    FROM g GROUP BY ALL
),
total AS (SELECT period, revenue AS revenue_all FROM w WHERE category = 'todos')
SELECT
    w.period,
    w.category,
    coalesce(w.orders, 0)::BIGINT AS orders,
    w.revenue,
    w.items::BIGINT AS items,
    avg_ticket(w.revenue, w.orders) AS avg_ticket,
    items_per_order(w.items, w.orders) AS items_per_order,
    w.orders_prior_year::BIGINT AS orders_prior_year,
    w.revenue_prior_year,
    growth(w.revenue, w.revenue_prior_year) AS revenue_growth,
    share(w.revenue, t.revenue_all) AS revenue_share,
    coalesce(w.orders, 0) < getvariable('min_pedidos') AS small_sample
FROM w
LEFT JOIN total t ON t.period = w.period
