# Padrões de regras de limpeza

Como transformar cada linha aprovada da tabela "Regras candidatas" numa declaração da seção `limpeza` do config (ver `../modelos/regras_config.yaml`).

## Qual ação?
| Pergunta | Se sim |
|---|---|
| A linha **não representa** um fato válido (registro vazio, chave nula, data impossível)? | **rejeitar** |
| O fato é válido, só a **forma** está errada (espaço, caixa, formato, vazio)? | **corrigir** (contada) |
| O fato é válido mas é de **outro tipo** (brinde, estorno, combustível, taxa)? | **manter e sinalizar** (`is_...`) |
| Não sei o que a linha significa | **não decidir**: pergunta ao dono do dado; até lá, manter e sinalizar |

Rejeitar demais é tão ruim quanto não limpar: a soma das rejeições acima do limite (1%) quase sempre indica que uma "sujeira" é, na verdade, um tipo de dado.

## Regras globais (o `limpar.py` aplica sozinho, a toda tabela)
| `_regra` | Quando | Observação |
|---|---|---|
| — (correção) | sempre | `TRIM`; texto vazio ou só espaços → nulo; contado como `vazio_para_nulo` por coluna |
| `invalid_number` | texto preenchido não converte para o tipo declarado | `_motivo` diz quais colunas; nunca vira nulo |
| `null_key` | coluna de `obrigatorias` ou da `chave` nula | — |
| `duplicate_key` | chave repetida (só se `chave` declarada) | **todas** as linhas da chave saem; nenhuma é escolhida |

## Regras específicas mais comuns
| Problema | Declaração | Ação típica |
|---|---|---|
| quantidade zero | `rejeicoes: {regra: quantity_zero, condicao: "quantity = 0"}` | rejeitar (se o perfil mostrou valor ~0) |
| valor negativo sem significado de devolução | `{regra: negative_amount, condicao: "amount < 0"}` | rejeitar |
| desconto com sinal trocado (desconto é negativo por definição) | `{regra: positive_coupon_discount, condicao: "coupon_discount > 0"}` | rejeitar, ou marcar se for estorno |
| fora da faixa válida | `{regra: out_of_range, condicao: "day NOT BETWEEN getvariable('day_min') AND getvariable('day_max')"}` | rejeitar (faixas em `parametros`) |
| data no futuro / placeholder (1900-01-01) | `{regra: invalid_date, condicao: "order_date > current_date OR order_date < getvariable('data_min')"}` | rejeitar |
| hora em texto `HHMM` | coluna `INTEGER` com `descartar: true` + derivadas `hh // 100`, `hh % 100` + regra de faixa | corrigir/derivar |
| brinde (valor 0, quantidade > 0) | `marcacoes: {nome: is_free_item, condicao: "amount = 0 AND quantity > 0"}` | manter e sinalizar |
| estorno (desconto positivo) | `marcacoes: {nome: is_refund_discount, condicao: "discount > 0"}` | manter e sinalizar |
| venda de outro tipo (combustível, taxa) | `marcacoes: {nome: is_merchandise, condicao: "NOT list_contains(getvariable('departamentos_fora'), department)"}` | manter e sinalizar |
| caixa misturada / grafias diferentes | `correcoes: {regra: ..., coluna: x, condicao: "x <> upper(x)", valor: "upper(x)"}` | corrigir |
| "sem informação" com vários nomes | **não padronizar** sem aprovação: "respondeu não sei" ≠ "fora da pesquisa" | manter como veio |
| ruído de ponto flutuante (`5.55E-17`) | tipo `DECIMAL(18,4)` resolve sozinho (vira 0.0000) | corrigir pelo tipo |
| duplicata exata num fato | **não deduplicar** sem aprovação: pode ser compra repetida; provar o grão por teste | manter |

## Ordem das regras
1. Globais primeiro (`invalid_number`, `null_key`), porque as regras seguintes dependem de valores tipados e chaves preenchidas.
2. Específicas da mais "estrutural" para a mais "de negócio": faixa → sinal → regras de valor.
3. `duplicate_key` por último. No `limpar.py` a repetição da chave é contada sobre **todas** as linhas tipadas: se duas linhas têm a mesma chave e uma delas sai antes por outro motivo, a outra ainda sai como `duplicate_key`. É o comportamento conservador (a chave era ambígua na origem). Mudar isso é decisão a registrar.

Uma linha leva **um** motivo, o da primeira regra que falhar. Por isso a contagem por regra depende da ordem: ao comparar com o perfil, lembre que o perfil mediu cada regra **sozinha**.

## Tipos
| Dado | Tipo |
|---|---|
| dinheiro, preço, desconto | `DECIMAL(18,4)` (arredondar só na exibição) |
| ID numérico grande | `BIGINT` |
| quantidade, dia, semana, hora | `INTEGER` |
| código que parece número (CEP, UPC, CPF) | `VARCHAR` |
| data | `DATE` (ou derivar de um dia-base: `getvariable('data_base') + (day - 1)`) |
| medida física contínua | `DOUBLE` só com `permitir_float: true` e decisão registrada |

## Nomes
snake_case, minúsculo, inglês, o mais perto do original (`AMOUNT` → `amount`). Colunas novas booleanas começam com `is_` ou `has_`. Colunas técnicas começam com `_` (`_regra`, `_motivo`, `_processado_em`, `_data_carga`).
