-- _auxiliar_exemplo.sql — modelo da skill /metricas (vai para sql/gold/metrics/_item.sql).
-- Origem: padrão de C:\Dashboard_Lakehouse\sql\gold\metrics\_item.sql (commit 6a3b3c8), decisões G26, G29.
-- O que adaptar: só as colunas que as métricas usam.
--
-- _item: cópia ENXUTA dos itens, materializada UMA vez (tipo "auxiliar" em METRICAS) e lida por várias métricas.
-- Nome com "_" = auxiliar: fica só na conexão, não é gravada na gold. Sai da memória (DROP) depois do último uso
-- (dicionário LIBERAR do build). No projeto de origem, isso tirou ~200 s e ~160 MB de pico da etapa de métricas.
SELECT order_id, day, category, quantity, amount
FROM sales_item
