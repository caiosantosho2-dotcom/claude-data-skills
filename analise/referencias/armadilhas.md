# Armadilhas da /analise (vindas de episódios reais)

Cada item: o que aconteceu (genérico), a regra que ficou e como checar.

## Métricas
1. **Mesmo nome, janelas diferentes.** "Base inteira" valia períodos 1–102 num relatório e 1–101 no painel: ticket 29,39 × 29,38.
   Os dois estavam certos para a sua janela.
   - Regra: a janela faz parte da definição. Um nome, uma janela; o outro número fica com o nome da fonte dele.
   - Checar: procurar o nome da métrica em todo o projeto e nos projetos de origem antes de criar.
2. **Três fórmulas para "dinheiro em risco".** (a) Σ prob × gasto médio × horizonte; (b) faturamento de quem passa do
   limiar, sem ponderar; (c) prob × faturamento por cliente.
   - Regra: escolher **uma**, listar as descartadas no dicionário e registrar a decisão. Uma conta parecida pode existir
     para outro fim (ex.: ordenar uma lista), mas **não é exportada nem chamada pelo mesmo nome nem mostrada em US$**.
3. **Média de médias × razão de somas.** "Ticket por segmento" era a média dos tickets dos clientes, não faturamento ÷ compras.
   - Regra: nomes distintos; dizer no dicionário qual é qual.
4. **Variante por filtro.** Com uma categoria selecionada, "cestas" passa a ser "cestas que têm a categoria". Com duas ou
   mais, o número não tem sentido.
   - Regra: declarar a variante com nome e condição; quando não faz sentido, não mostrar número ("selecione uma").
5. **Nomes que confundem.** "Clientes ativos" (compra nas últimas 8 semanas) × "clientes com compra na janela de 26 semanas".
   - Regra: nome diferente para cada universo.
6. **Escala misturada.** Percentual 0–100 nos modelos e fração 0–1 nos contratos.
   - Regra: uma escala nos dados, conversão em um lugar só (exportação/exibição), declarada no dicionário.
7. **Arredondar cedo.** Dinheiro com 2 casas na camada limpa afastou os totais do gabarito; arredondar só na exibição.
8. **Razão espalhada.** Toda divisão escrita à mão é uma definição nova em potencial.
   - Regra: razões numa macro/função única; se o projeto tiver teste "nenhum `/` nos SQL de métricas", respeitar.

## Ordem, régua e objetivo
9. **Uma ordem para duas perguntas.** Ordenar por prob × valor perdeu da régua em precisão em 6 de 6 capacidades
   (13% × 28% com N = 100), porque risco e valor tinham correlação −0,75. Só pela probabilidade: ganhou em 6 de 6 (32% × 28%).
   - Regra: um objetivo por pergunta, cada um comparado com a régua **na sua métrica**; mostrar a troca entre eles.
10. **Derrota escondida.** Num objetivo o modelo perdeu da régua em 1 de 6 capacidades.
    - Regra: a derrota aparece no relatório e no painel, sem esconder.
11. **Número fixo no texto.** Uma nota de "o modelo superestima no topo" usava um número de consulta avulsa.
    - Regra: todo número citado vem de uma coluna calculada e conferida; nenhum número digitado no texto/painel.

## Seleção, vazamento e confusão
12. **Seleção com dado do futuro.** O teste histórico usava a lista de pares de hoje (escolhida com dados posteriores à foto).
    - Regra: refazer a regra na janela da foto; conferir que a mesma regra reproduz a lista de hoje na janela de hoje.
13. **Atributo posterior.** Segmento atual calculado em janela posterior à foto.
    - Regra: no teste, só o recorte que não depende dele (ex.: "todos"); colunas nulas nos demais.
14. **Grupo sinalizado mais ativo.** Comparação bruta inflada.
    - Regra: padronização direta por faixa de atividade; mostrar bruta e ajustada.
15. **"Não compra" ≠ "compra em outro lugar".** Os primeiros pares de "compra A e não leva B" eram ração e fralda:
    quem não tem cachorro ou bebê não compra. O teste deu zero no intervalo (7,3% × 5,8%).
    - Regra: identificar produtos/eventos **de condição** (pet, bebê, álcool, tabaco, saúde) e exigir que A esteja no mesmo grupo.
      Depois da regra: 23,1% × 13,7% (+9,4 pp, IC 6,1 a 12,9).
16. **Ética e regulação.** Ofertar tabaco, fórmula infantil ou com base em dado de saúde.
    - Regra: lista de exclusão decidida pelo Caio, no config, com o motivo; vale nas duas fotos.
17. **Sazonal dominando a lista.** Um item de feriado ocupou os 10 primeiros pares porque a janela pegou o feriado.
    - Regra: sazonalidade por regra (fração no pico) com limite escolhido na distribuição; e **diversidade** (no máximo k por item)
      quando a restrição é "N campanhas diferentes".
18. **Uma regra por vez.** Quando várias regras mudam o resultado, mostrar etapas cumulativas: isola a que importa
    (no caso, condição/exclusão mudaram tudo; sazonalidade não mudou o teste, só a lista de hoje).

## Leitura
19. **Teto como promessa.** Valor potencial = clientes × gasto típico supõe conversão total, sem custo nem margem.
    - Regra: "até", com as hipóteses escritas.
20. **Calibração descrita como correção.** Esperadas > reais no topo descreve o teste (duas fotos); não aplicar fator sem decisão.
21. **Amostra pequena com duas definições.** Duas fontes com critérios diferentes (fração do valor × n compradores).
    - Regra: escolher o mais conservador (qualquer um dos dois marca) e registrar; mostrar quantos itens ficaram fora.
22. **Recorte vazio.** Grupo sem nenhum item válido num período curto.
    - Regra: prever no relatório/painel ("sem dados suficientes"), não deixar quebrar nem inventar.
