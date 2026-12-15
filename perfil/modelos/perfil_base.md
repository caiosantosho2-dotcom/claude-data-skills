# Perfil — <base> (<data>)

> Para que serve: conhecer a base antes de limpar. Só leitura, nada foi alterado.
> Decisão que a base apoia: <uma frase>.
> Fonte: <caminho dos dados, carga/versão lida> · Consultas: `sql/perfil/` · Ambiente: <python, duckdb>.

**Resumo em 5 linhas:** <o que tem, o que está bom, o que é estranho, quantas regras candidatas, o que precisa de resposta do dono do dado>.

## 1. Tabelas e grão
| tabela | linhas | o que é uma linha (grão) | chave | linhas = distintos? | chave nula | duplicatas exatas |
|---|---:|---|---|---|---:|---:|
| <t> | <n> | <um item de uma cesta> | `<col1, col2>` | <n> = <n> ✅ | 0 | 0 |

## 2. Cobertura
| tabela | período | entidades distintas | buracos no tempo |
|---|---|---|---|
| <t> | <início> a <fim> | <n clientes · n lojas · n produtos> | <nenhum / quais> |

**Conclusão:** <...>

## 3. Perfil por coluna
<!-- cole aqui a saída do modelos/perfil.py de cada tabela e comente o que importa -->
### <tabela>
| coluna | tipo inferido | nulos | distintos | mín | máx | negativos | zeros | outliers | valores estranhos | significado de negócio |
|---|---|---:|---:|---|---|---:|---:|---|---|---|
| `<col>` | número | 0 | <n> | <x> | <y> | 0 | <n> | <p99 / máx> | <...> | <o que a coluna quer dizer; sinal, unidade, se já é líquido> |

**Conclusão:** <...>

## 4. Valores estranhos e o que significam
<!-- um bloco por achado: número, onde mora, hipótese de negócio -->
- **<achado>:** <n> linhas (<%>), <valor envolvido>. Mora em <grupo>. Hipótese: <devolução / brinde / outra unidade / registro vazio>. Status: <confirmado pelo dado / pergunta ao dono>.

## 5. Relações entre tabelas
| de → para | chave | órfãos (linhas · chaves) | nunca usados | cardinalidade conferida |
|---|---|---|---:|---|
| <fato> → <cadastro> | `<fk>` | 0 · 0 | <n> | <1 cesta = 1 cliente ✅> |

## 6. Comparação com o gabarito
| número | gabarito | encontrado | diferença | explicação |
|---|---:|---:|---:|---|
| <linhas de vendas> | <n> | <n> | 0 | – |

## 7. Vira teste automático (confirmado, não é regra de limpeza)
- <chave única; 0 órfãos; todo texto converte; ...>

## 8. Perguntas para o dono do dado
1. <o que significa o código "A" no estado civil?>
2. <quantidade zero é registro cancelado?>

## 9. Regras candidatas
> Propostas. Viram regra só depois de aprovadas pelo Caio e registradas no documento de decisões. Entrada do `/limpeza`.

| tabela | coluna | problema | linhas afetadas | % | regra proposta | ação |
|---|---|---|---:|---:|---|---|
| <t> | `<col>` | <quantidade zero> | <n> | <0,56%> | `<quantity = 0>` → motivo `<quantity_zero>` | rejeitar |
| <t> | `<col>` | <texto vazio> | <n> | <%> | `TRIM` e vazio → nulo | corrigir |
| <t> | `<col>` | <item grátis> | <n> | <%> | `<amount = 0 AND quantity > 0>` → `<is_free_item>` | manter e sinalizar |
| <t> | `<col>` | <não converte para número> | 0 | 0% | guarda para cargas futuras (`invalid_number`) | rejeitar |

**Soma das rejeições propostas por tabela:** <t>: <n> linhas (<%>) — limite do projeto: <1%>. <Se passar do limite: o que isso diz sobre a regra?>
