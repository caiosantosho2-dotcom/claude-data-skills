# Limpeza — <base> (<data>)

> Regras aprovadas em `docs/perfil_<base>.md` (<data da aprovação>). O porquê de cada regra: documento de decisões, <IDs>.
> Comando: `python scripts/limpar.py` · Declaração: seção `limpeza` do `config.yaml` · Ambiente: <python, duckdb>.

**Primeira linha: "tudo verde" ou a lista do que precisa de atenção.**

## Números da última execução
<!-- numeros:inicio -->
<!-- o limpar.py escreve aqui: reconciliação por tabela e regra / ação / linhas afetadas / % / motivo -->
<!-- numeros:fim -->

## Perfil × limpeza (cada regra bateu com o que o perfil mediu?)
| tabela | regra | linhas no perfil | linhas na limpeza | diferença | explicação |
|---|---|---:|---:|---:|---|
| <t> | `<quantity_zero>` | <n> | <n> | 0 | – |

## Conferência por outro caminho (`sql/conferencia/`)
| verificação | esperado | obtido | diferença | status |
|---|---:|---:|---:|---|
| linhas: bruto = limpo + rejeitado | <n> | <n> + <n> | 0 | ✅ |
| dinheiro: bruto = limpo + rejeitado | <US$> | <US$> + <US$> | <0,00> | ✅ |
| por período (n períodos) | diferença ≤ <US$ 0,01> | <máx> | – | ✅ |
| gabarito externo: <nome> | <n> | <n> | <0> | ✅ |
| idempotência: 2ª rodada | mesmos números | <iguais> | – | ✅ |

## E daí?
- **Conclusão:** <a base limpa tem X linhas; saíram Y (Z%), quase tudo por <regra>, com US$ W envolvidos>.
- **Impacto nos totais:** <o total de dinheiro mudou quanto e por quê>.
- **O que ficou marcado (não removido):** <is_...: n linhas; quem decide excluir é a métrica>.
- **Limitações:** <o que a limpeza não resolve; códigos sem dicionário; cobertura parcial>.
- **Pendências para o Caio:** <...>
