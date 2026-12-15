# Método da /analise — detalhe
Lido só quando necessário. A margem de erro (intervalo, bootstrap, múltiplas comparações, leitura pelo zero, como
comunicar): intervalo de 95% por bootstrap pela unidade independente (cliente, não linha), semente fixa, correção
de Holm para várias comparações; se o intervalo cruza zero, a diferença não está comprovada. Comunicar sempre o
intervalo e o limite inferior.

## 1. Decisão
- Toda análise responde a **uma** pergunta com **decisor**, **restrição** e **ação**. Ex.: "se o CRM só aciona N clientes,
  quem priorizar?"; "quais 3 departamentos atacar primeiro?"; "com 3, 5 ou 10 campanhas, quais pares ofertar?".
- A restrição define a métrica: com capacidade N, a métrica é "nos N primeiros" (precisão@N, valor capturado@N), não a AUC geral.
- "Como estamos?" é descritivo. "O que fazer agora, com o que temos?" é decisão. Só o segundo precisa desta skill inteira.

## 2. Janela e universo
- Fim dos dados = **último período completo**, encontrado pelo dado (ex.: semana com 7 dias), não por número fixo.
- "Base inteira" precisa de definição explícita (períodos 1–N). Duas janelas com o mesmo nome dão números diferentes.
- Universo declarado (ex.: só mercadoria; quem tem atributo X). Atributo com cobertura parcial: a conclusão vale só para quem tem.

## 3. Exploratória
- Percentis, n, tempo, sazonalidade, concentração, correlação entre variáveis candidatas.
- **Sazonalidade por regra, não por lista:** fração do valor nas k semanas de pico; uniforme em 52 semanas e k = 4 ≈ 7,7%.
  Escolher o limite olhando a distribuição (mediana, p90) e registrar.
- Antes de combinar duas variáveis numa ordem (risco × valor), medir a correlação entre elas: se for forte e negativa,
  a combinação troca uma pela outra.

## 4. Régua antes de modelo
- Régua = regra que qualquer pessoa do negócio aplicaria sem modelo: mais tempo sem comprar, maior gasto, mesmo período
  do ano anterior, média de todos.
- Mesma métrica, mesma validação, mesmo N. **Mostrar sempre**, inclusive quando a régua ganha ou empata.
- Modelo sem ganho relevante sobre a régua → recomendar a régua (mais simples de explicar e manter).

## 5. Validação do jeito que vai ser usado
- **Corte no tempo (foto):** variáveis, escolha de pares/segmentos/listas e treino só com dados até T; desfecho depois de T.
- Refazer a **mesma regra** na janela da foto, não reaproveitar a lista de hoje. Conferir que a regra, aplicada na janela
  de hoje, reproduz exatamente a lista de hoje (prova de que é a mesma regra).
- Atributos calculados depois de T (segmento atual, ranking atual) não entram no teste; deixar a coluna nula fora do recorte válido.
- Mais de uma foto quando possível; relatar a média e cada foto.
- A validação confirma a **regra**, não os itens de hoje: dizer quanto a lista da foto e a de hoje se sobrepõem.

## 6. Comparação justa
- Grupo sinalizado costuma ser diferente (mais ativo, maior). Comparar com unidades parecidas:
  **padronização direta** por faixas (quartis de atividade com cortes até a foto) → `modelos/padronizacao_direta.sql`.
- Mostrar a taxa bruta e a ajustada; a frase do painel/relatório usa a ajustada.
- Confusão residual: o ajuste por uma variável não elimina as outras; escrever isso nas limitações.

## 7. Tamanho do efeito e impacto
- Sempre: diferença absoluta (pp, US$), razão (1,7×), n.
- Impacto para planejar = **limite inferior** do intervalo.
- **Valor potencial é teto:** supõe conversão de 100%, sem custo/margem quando a base não tem. Escrever "até".
- Calibração: soma das probabilidades × eventos reais nos N primeiros; modelos costumam superestimar no topo da lista.
  Descreve o teste; não é fator de correção sem decisão.

## 8. Causalidade
- Observacional (ninguém recebeu a ação) → associação. Frase: "a regra aponta clientes que, sozinhos, passaram a fazer X
  mais que os parecidos".
- Efeito da ação → recomendar experimento com grupo de controle (A/B, holdout) como próximo passo.

## 9. Escolhas de negócio que pedem o Caio
- Limiares (lift mínimo, n mínimo, sazonalidade), listas de exclusão (ética, saúde, regulação), objetivo da ordem,
  quantos itens em destaque. Propor com números (distribuição, quantos entram/saem) e esperar a decisão.

## 10. Escrever
- Números com unidade, n e janela. Percentual < 10% com 1 casa.
- Resultado contra a expectativa: registrar como está, explicar o mecanismo com números, propor a mudança — sem forçar.
- Tabelas antes/depois quando uma regra nova muda o resultado (etapas cumulativas, uma regra por vez).
