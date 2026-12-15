-- base_exemplo.sql — modelo da skill /metricas (vai para sql/gold/base/01_sales_item.sql).
-- Origem: padrão de C:\Dashboard_Lakehouse\sql\gold\base\03_sales_item.sql (commit 6a3b3c8), decisões G14, G23, A1.
-- O que adaptar: fontes, colunas e o universo. A base comum são views criadas em ordem pelo prefixo numérico
-- (01_, 02_, ...); o nome da view é o que vem depois do prefixo (aqui: sales_item).
--
-- sales_item: o UNIVERSO das métricas, definido uma vez. Toda métrica lê daqui (ou de uma auxiliar que lê daqui).
-- A silver guarda tudo e marca (ex.: is_regular); quem exclui é a gold, aqui, num lugar só.
-- LEFT JOIN em toda dimensão: um JOIN comum faria sumir a linha sem dimensão. O órfão (-1) foi contado na silver.
-- is_regular NULL (órfão no -1) fica fora do universo: a contagem de órfãos da silver diz quantos são.
SELECT
    f.order_id,
    f.entity_id,
    f.day,
    f.quantity,
    f.amount,
    COALESCE(e.category, 'UNKNOWN') AS category
FROM fact_orders f
LEFT JOIN dim_entity e ON e.entity_id = f.entity_id
WHERE f.is_regular
