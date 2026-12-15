# Armadilhas aprendidas (limpeza)

Lições do lakehouse do Caio, generalizadas. Leia ao declarar regras e ao explicar números que não bateram.

1. **`TRY_CAST` sozinho esconde erro.** Ele devolve nulo quando não converte, e o nulo passa como "sem informação". Sempre comparar: texto preenchido **e** resultado nulo = `invalid_number`, rejeitado com a coluna no motivo.
2. **O leitor de CSV também converte.** O DuckDB lê campo vazio ou só com espaços como nulo antes de qualquer regra. Por isso o perfil conta nulos e vazios juntos, e a contagem `vazio_para_nulo` da limpeza pode dar 0 num CSV mesmo havendo campos em branco.
3. **Dinheiro em `DOUBLE` não fecha.** Somas em ponto flutuante divergem do arquivo; em 2 casas decimais a divergência foi de US$ 0,10 num total de 8 milhões. `DECIMAL(18,4)` bateu no centavo.
4. **Regras se sobrepõem.** O perfil mede cada regra sozinha; a limpeza aplica em ordem, e uma linha só leva um motivo. Uma expectativa de "10 estornos" virou 2 porque 8 já saíam por quantidade zero. Antes de declarar "não bateu", conferir a sobreposição.
5. **Nunca ajustar a regra para forçar o número.** Número diferente do esperado: investigar, explicar no relatório e deixar o ❌ visível até o Caio decidir. Às vezes quem está errado é a expectativa (corrigir a expectativa é decisão registrada).
6. **Rejeitar "o que não é o negócio" estoura o limite.** Venda de outro tipo (combustível, taxas) é verdade: marcar e deixar a métrica decidir. Rejeitar teria dado 1,8% e parado o processo — o limite funcionou como alarme de regra errada.
7. **Chave repetida não se resolve escolhendo uma.** "Fica a mais recente" é regra de negócio, não limpeza. Sem regra aprovada, todas as linhas da chave vão para rejeitados.
8. **Condição nula.** `quantity = 0` com `quantity` nula dá nulo, não falso. Rejeitar só o que comprovadamente falha (`COALESCE(cond, false)`); marcação nula continua nula (não vira `false`).
9. **Nulo tem dois significados.** "Fora da pesquisa" (nulo + `has_...= false`) é diferente de "respondeu Unknown" (texto mantido). Não preencher nulo com `'Unknown'` nem o contrário.
10. **Os rejeitados guardam o texto original.** Para investigar depois, o rejeitado precisa do valor como chegou (ex.: `abc`, `2360`), não do valor tipado (que seria nulo).
11. **Conferência circular não confere.** Reconciliar usando o mesmo SQL da limpeza só prova que o código concorda consigo mesmo. A conferência lê o bruto com SQL próprio.
12. **Conferir por período, não só no total.** Totais iguais podem esconder dinheiro trocado de semana. Soma por período, diferença máxima ≤ tolerância declarada.
13. **Idempotência:** gravar com troca atômica (arquivo temporário + `os.replace`, ou `overwrite` no Delta). Rodar duas vezes tem que dar os mesmos números, sem duplicar.
14. **Falha não apaga a versão anterior.** Se a rejeição passa do limite, a tabela limpa nova não é gravada e a anterior continua lá: o código de saída 1 e o relatório com status `erro` é que avisam. Não usar a tabela limpa de uma rodada que falhou.
15. **Memória:** janela (`count(*) OVER (PARTITION BY chave)`) numa tabela de milhões é pesada; declare `chave` só em cadastros (dimensões). No fato, o grão é provado por teste (contagem em faixas se precisar).
16. **Limite do DuckDB e barra de progresso:** `memory_limit` e `threads` do config em toda conexão; barra de progresso desligada (trava o notebook no VS Code).
