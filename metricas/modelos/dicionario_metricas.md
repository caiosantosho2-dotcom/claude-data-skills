# Dicionário de métricas — NOME_DO_PROJETO

<!-- Modelo da skill /metricas (vai para docs/dicionario_metricas.md). Origem: as macros comentadas de
C:\Dashboard_Lakehouse\sql\gold\metricas.sql, a tabela "Grãos e dimensões" e as decisões G1-G4, G10 do documento de
decisões (commit 6a3b3c8). Uma linha por métrica que o consumidor vê. Se duas telas mostram "o mesmo" número com regras
diferentes, são DUAS métricas com nomes diferentes, ou uma decisão a tomar com o Caio. -->

Atualizado em DD/MM/AAAA. Fonte das regras: `docs/decisoes_arquitetura.md`.

## Métricas

| Métrica (nome na gold) | Nome no consumidor | Definição de negócio | Fórmula (macro) | Grão | Universo e filtros | Período | Unidade | Casas na exportação | Decisão |
|---|---|---|---|---|---|---|---|---|---|
| `avg_ticket` | Ticket médio | Quanto um pedido rende em média | `avg_ticket(sum(amount), count(DISTINCT order_id))` | período × categoria | `sales_item` (só `is_regular`); todas as lojas | os de `gold.metricas.periodos` | R$ por pedido | 2 | G? |
| `revenue_growth` | Variação do faturamento | Crescimento contra o mesmo período do ano anterior | `growth(revenue, revenue_prior_year)` | período × categoria | idem; ano anterior = dia − 364 | sem valor na base inteira | fração (0-1) | 4 | G? |
| `revenue_share` | Participação | Quanto a categoria pesa no faturamento do período | `share(revenue, revenue_todos)` | período × categoria | idem | idem | fração (0-1) | 4 | G? |

## Regras que valem para todas
- **Amostra pequena:** `small_sample = pedidos < min_pedidos` (config). O consumidor mostra o aviso; o número não some.
- **Sem dado:** divisão por zero = nulo (JSON `null`), nunca 0.
- **Métricas que não somam** (ticket, distintos, taxas) são calculadas em cada recorte, nunca somadas de recortes
  menores.
- **Recorte de um elemento × vários:** diga o que acontece quando o filtro tem mais de um valor (ex.: "selecione um
  departamento" para os cards que não somam).

## Perguntas em aberto (para o Caio)
- ...
