# Armadilhas aprendidas (perfil)

Lições do projeto de lakehouse do Caio, generalizadas. Leia antes de escrever conclusões e regras candidatas.

1. **Ler como texto primeiro, tipar depois.** Ler com tipo automático esconde o problema: o leitor converte, arredonda ou transforma em nulo sem avisar. Tudo como texto, e o tipo é o que a medida mostra (% que converte).
2. **Grão se prova com número.** "Parece único" não vale. `linhas = distintos` com diferença 0 e 0 nulos. Se a tabela é grande demais, conte em faixas (`chave % 10`) e mostre que todas dão 0.
3. **Negativo e zero têm significado de negócio.** Desconto negativo é a convenção da origem, não erro. Valor zero com quantidade > 0 é brinde (manter). Quantidade zero com valor quase zero é registro vazio (rejeitar). Antes de propor "rejeitar", escrever o que a linha significa.
4. **Outlier costuma morar num grupo.** Quantidades de 90 mil eram combustível (outra unidade), não erro de digitação. Sempre quebrar o achado por categoria antes de decidir.
5. **"Não é o negócio principal" não é sujeira.** Combustível, taxas e cupons registrados como produto são vendas reais de outro tipo: manter e sinalizar (coluna `is_...`). Rejeitar teria passado do limite de 1% e escondido faturamento real. A exclusão é decisão da métrica, não da limpeza.
6. **"Sem informação" tem vários nomes e dois significados.** `Unknown`, `None/Unknown`, `U`: contar cada um. "Respondeu não sei" é diferente de "não está na pesquisa" (nulo). Não padronizar os dois num valor só.
7. **Não traduzir código sem dicionário.** Estado civil `A`/`B`: virou pergunta ao dono do dado, não rótulo inventado.
8. **Período que vem no arquivo manda.** A semana do arquivo não era `ceil(dia/7)` (começava no dia 6). Calcular a semana teria deslocado todo o faturamento semanal.
9. **Dinheiro com 4 casas.** Havia ruído de ponto flutuante (`5.55E-17`). Em 2 casas, a soma divergia US$ 0,10 do total do arquivo; em `DECIMAL(18,4)`, bateu. Arredondar só na exibição.
10. **Cruzar regras antes de prometer números.** Uma expectativa ("10 estornos") contava antes de outra regra (quantidade zero) tirar 8 deles. Ao propor várias regras, medir a sobreposição: o número final é depois de todas, na ordem.
11. **Gabarito externo é ouro, mas também pode estar errado.** Diferença com o gabarito: investigar e explicar. Nunca ajustar a regra para "forçar" bater. Diferença aceita = registrada com o motivo e o valor (ex.: 3 produtos, US$ 459,66, 0,006%).
12. **Cobertura parcial limita a análise.** Só 32% dos clientes tinham demografia: qualquer conclusão com demografia vale para esse terço, que pode não representar o todo. Escrever isso no perfil.
13. **Memória.** `COUNT(DISTINCT)` de várias colunas numa tabela de milhões estoura o notebook: uma consulta por vez, `memory_limit`, faixas. Barra de progresso do DuckDB desligada (trava o notebook no VS Code).
14. **Delta lido pelos arquivos conta em dobro.** Versões antigas ficam na pasta. Sempre pelo `_delta_log`.
15. **Registro "Esperado × encontrado".** Escrever o número esperado antes de rodar (do gabarito ou da intuição) e comparar depois. Surpresa = achado a explicar.
