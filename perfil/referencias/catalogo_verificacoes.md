# Catálogo de verificações do perfil

Leia quando for montar as consultas de uma tabela. Cada verificação: **o que medir**, **como interpretar**, **o que pode virar**.

## Por tabela
| Verificação | Como medir | Interpretação | Pode virar |
|---|---|---|---|
| Grão | escrever em palavras o que é uma linha | se não dá para escrever, não dá para somar | — |
| Chave única | `count(*)` = `count(DISTINCT chave)` | diferença > 0: chave errada ou duplicata | teste automático; ou regra `duplicate_key` |
| Chave sem nulo | `count(*) FILTER (WHERE chave vazia)` | nulo em chave = linha que não se liga a nada | regra `null_key` |
| Duplicata exata | `GROUP BY` todas as colunas `HAVING count(*) > 1` | pode ser compra repetida legítima; **perguntar** | teste; regra só com aprovação |
| Contagem vs. gabarito | contagem da origem vs. número externo | diferença tem que ter explicação | registro no documento |
| Arquivo só com cabeçalho | 0 linhas de dado | erro na origem, não "base vazia" | erro da carga |

## Por coluna (todas)
| Verificação | Interpretação |
|---|---|
| Nulos e vazios (`''`, só espaços) | vazio e nulo são a mesma coisa? Normalmente sim → `TRIM` e vazio vira nulo (regra **corrigir**, contada) |
| Espaço extra (`col <> TRIM(col)`) | junções falham em silêncio; `TRIM` global |
| Distintos | 1 distinto = coluna constante (inútil?); distintos = linhas = candidata a chave |
| Top valores | mostra códigos de "sem informação" e categorias dominantes |
| Comprimento mín/máx | código com tamanhos diferentes (`930` e `0930`; zeros à esquerda perdidos) |

## Colunas numéricas
| Verificação | Interpretação |
|---|---|
| % que converte | < 100%: ver os que não convertem (vírgula decimal? texto "N/A"?) |
| Negativos | devolução? desconto (negativo **por definição**)? estorno? Descobrir o sinal de cada coluna antes de qualquer regra |
| Zeros | brinde (valor 0, quantidade > 0)? registro vazio (quantidade 0)? Zero em valor e zero em quantidade significam coisas diferentes |
| Quantis p01/p50/p99 e máx | máx muito acima do p99 = outlier; **antes de chamar de erro**, ver em qual grupo ele mora (unidade diferente: litros, kg) |
| Casas decimais | mais de 4 casas ou notação científica (`5.55E-17`) = ruído de ponto flutuante na origem; dinheiro em `DECIMAL(18,4)` resolve; 2 casas podem fazer o total divergir |
| Dinheiro | somar o valor envolvido em cada achado; 14 mil linhas com US$ 19 é diferente de 14 mil linhas com US$ 1 milhão |
| Código que parece número (CEP, UPC, código de cupom) | fica **texto**: número perde zero à esquerda |

## Colunas de data e período
| Verificação | Interpretação |
|---|---|
| mín/máx | período coberto; datas no futuro ou em 1900 = placeholder |
| buracos | períodos sem nenhuma linha: falha de carga ou loja fechada? |
| primeiro e último período incompletos | semana com 5 dias no começo/fim distorce média semanal |
| período derivado (semana, mês) | se o arquivo traz a semana, **use a do arquivo**; calcular a partir do dia pode não bater com o calendário da origem |
| hora em texto (`HHMM`) | hora ≤ 23, minuto ≤ 59, sempre o mesmo comprimento |

## Colunas de texto / categoria
| Verificação | Interpretação |
|---|---|
| jeitos de dizer "não sei" | `Unknown`, `None/Unknown`, `U`, `N/A`, `-`: contar cada um. "Respondeu não sei" ≠ "fora da pesquisa" (nulo) |
| categorias que se misturam | `None/Unknown` mistura "nenhum" com "não sabemos": não dá para separar, documentar |
| faixas (idade, renda) | ordem natural que o texto não guarda → coluna de ordem |
| categorias que não são o negócio principal | combustível, taxas, cupons como "produto": não é sujeira, é **outro tipo** de venda → manter e sinalizar |
| códigos sem dicionário | não traduzir até confirmar o significado → pergunta ao dono |

## Entre tabelas
| Verificação | Interpretação |
|---|---|
| fato → cadastro (órfãos) | venda sem produto cadastrado: perde-se a categoria. Contar linhas e valor |
| cadastro → fato (nunca usados) | normal (produto sem venda); só informar |
| cardinalidade | 1 cesta = 1 cliente, 1 loja, 1 dia? Se não, ticket médio e itens por cesta ficam errados |
| cobertura de atributo | quantos clientes têm demografia? Se só uma parte, a análise com esse atributo vale só para ela |

## Formato das regras candidatas
- Uma linha por regra; `linhas afetadas` e `%` **medidos** (bloco 11 do `modelos/perfil_consultas.sql`).
- `ação`: **rejeitar** (a linha não é um fato válido), **corrigir** (o fato é válido, a forma está errada: espaço, vazio, formato), **manter e sinalizar** (fato válido de outro tipo: coluna booleana nova).
- Somar as rejeições por tabela e comparar com o limite do projeto (padrão 1%). Passou? Provavelmente é um tipo de dado, não sujeira.
- Regra com 0 linhas hoje entra como guarda para cargas futuras (conversão, chave nula, faixa).
