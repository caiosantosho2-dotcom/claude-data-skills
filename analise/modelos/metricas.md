# Dicionário de métricas — <projeto>

> Regra: **cada métrica tem uma definição só.** Antes de criar uma, procurar aqui (e no código) um nome parecido.
> Mesmo nome com conta diferente = conflito: resolver (escolher uma, renomear a outra) e registrar no documento de decisões.
> Toda razão é calculada num lugar só (macro/função), e o resto do código chama esse lugar.

## Convenções
- Percentuais: <fração 0–1 nos dados; 0–100 só na exibição> (escolher **uma** escala e dizer onde converte).
- Dinheiro: <tipo, ex.: decimal com 4 casas; arredonda só na exibição>.
- Janela padrão: <ex.: até o último período completo; "base inteira" = períodos 1–N>.
- Universo padrão: <ex.: só itens de mercadoria, quantidade > 0>.
- Amostra pequena: <regra, ex.: < 30 compradores ou < 0,1% do faturamento → sem número>.

## Métricas
| Nome | Definição (uma frase) | Fórmula | Grão | Filtro / universo | Janela | Unidade | Onde é calculada | Decisão |
|---|---|---|---|---|---|---|---|---|
| faturamento | soma do valor vendido | `SUM(valor)` | período × grupo | universo padrão | do período | US$ | `<arquivo/macro>` | <ID> |
| ticket_medio | valor por compra | `faturamento ÷ COUNT(DISTINCT compra)` | período × grupo | universo padrão | do período | US$ | `<macro razao>` | <ID> |
| <nome> | | | | | | | | |

## Variantes declaradas (não são conflito, mas têm nome próprio)
| Métrica base | Variante | Quando vale | Diferença |
|---|---|---|---|
| ticket_medio | ticket_medio_1_categoria | filtro com uma categoria | denominador = compras **que têm** a categoria |

## Métricas descartadas (não usar)
| Nome / fórmula | Por que saiu | Substituída por | Decisão |
|---|---|---|---|
| <ex.: valor em risco = Σ prob × gasto> | 3 fórmulas para o mesmo nome | <definição única> | <ID> |

## Métricas que parecem iguais e não são
| A | B | Diferença | Cuidado |
|---|---|---|---|
| <ex.: "clientes ativos" (compra nas últimas 8 semanas)> | <"clientes com compra na janela"> | janela | nomes distintos para não confundir |
| <média dos tickets dos clientes> | <faturamento ÷ compras> | média de médias × razão de somas | não chamar as duas de "ticket" |
