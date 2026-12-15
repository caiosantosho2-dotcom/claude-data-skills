-- fact_exemplo.sql — modelo da skill /lakehouse (vai para sql/silver/fact_<assunto>.sql).
-- Origem: padrão de C:\Dashboard_Lakehouse\sql\silver\fact_sales.sql (commit 6a3b3c8), decisões P2, S20, A1.
-- O que adaptar: tabelas, colunas e dimensões. No config, a entrada desta tabela leva:
--   grao_de: <tabela da clean>   -> o build confere linhas da clean = linhas do fato (nada some nem duplica)
--   contagens com orfaos: true   -> quantas linhas caíram no -1; acima de limite_rejeicao = erro, nada gravado
--
-- Uma linha por <grão da clean de origem>. Todas as junções com dimensão são LEFT JOIN: um JOIN comum faria a linha
-- sem dimensão SUMIR em silêncio. O órfão vira -1 e é contado.
-- Dimensões já gravadas são lidas pelo nome curto (o build registra cada uma depois de gravar).
SELECT
    f.order_id,
    COALESCE(e.entity_id, -1)  AS entity_id,
    f.day,
    f.quantity,
    f.amount,
    e.is_regular,               -- atributo de negócio copiado da dimensão para filtrar sem junção
    f.is_free_item,             -- marcação que veio da clean
    f._data_carga,
    f._processado_em
FROM clean_orders f
LEFT JOIN dim_entity e ON e.entity_id = f.entity_id
