# As 5 checagens em detalhe

## Princípios
- **Mostrar o número.** Toda linha tem esperado, obtido e diferença. "Bate" sem número não é validação.
- **Igualdade, não tolerância**, na precisão em que o número é publicado. Tolerância só com motivo (ex.: último dígito
  arredondado quando o outro caminho soma em `DOUBLE` e a origem em `DECIMAL`), escrita na linha.
- **Independência:** o outro caminho não pode usar o código, as views, as macros nem os parâmetros derivados que geraram
  o número. Pode usar a mesma fonte crua e os mesmos parâmetros de config.
- **Conferência que vira código** (script com código de saída 1 em falha) protege as próximas mudanças; consulta avulsa não.
- Validar o que decide: poucas checagens bem escolhidas valem mais que muitas circulares.

## 1. Outro caminho
| Forma | Exemplo |
|---|---|
| Outra consulta, direto da fonte | ticket = soma do valor ÷ compras distintas, direto da tabela limpa, sem a camada de métricas |
| Outra agregação | somar por período e comparar com o total; somar as partes (segmentos) e comparar com o "todos" |
| Outra ferramenta | SQL × Python; para modelo, recalcular a AUC pelas notas gravadas |
| Cálculo à mão numa amostra | 1 unidade/par de referência fixado no config, refeito passo a passo (n, com, sem, mediana) |
| Mesma regra, outra janela | a regra refeita na janela de hoje tem de reproduzir exatamente a lista gravada |
| Comparação pela chave e pela ordem | separa erro de valor de erro de ordem |

## 2. Reconciliação com o bruto
- Linhas: entrada = saída + rejeitados, por tabela; rejeitados por motivo, com %; limite de rejeição do projeto.
- Valor: soma por período no bruto (convertida no outro caminho, com o mesmo tipo) = limpo + ajustes/rejeitados;
  reportar diferença máxima e quantos períodos diferem.
- Estrutura: chave única no grão; órfãos contados (inclusive os apontados para "desconhecido"); partes somam o todo;
  `com + sem = total` em toda linha.
- Entre camadas: cada camada reconcilia com a anterior, e a última com o bruto.

## 3. Gabarito externo
- **Congelado e independente:** cópia de uma versão fixa (tag, data), com integridade conferida (hash por arquivo).
  Nunca a pasta viva que passou a receber a própria saída — compararia a saída com ela mesma.
- Fora do git se for dado; o caminho e o comando para recriá-lo ficam no CLAUDE.md do projeto. Se o gabarito faltar,
  a conferência **falha** (código 1), não passa em silêncio.
- Diferença: `EXPLICADA` só com motivo na lista de exceções do config **e** decisão no documento de decisões.
  Sem os dois: `FALHA`. A explicação nova é decisão do Caio.
- Arquivo novo que não existe no gabarito: conferido pelo caminho 1 (outro caminho), declarado na validação.
- Números que mudam por definição (data de geração, commit, bytes) ficam fora da comparação, listados.

## 4. Sanity check de negócio
- **Grandeza:** ticket, itens por compra, % de desconto, clientes ativos, faturamento por semana dentro do esperado do varejo
  ou do próprio histórico; mudança brusca contra o período anterior pede explicação.
- **Sinal:** quantidade > 0, desconto ≤ 0 (ou na convenção do projeto), valor ≥ 0; estornos positivos contados.
- **Faixa:** proporções em 0–1; probabilidades em 0–1 e soma = eventos esperados; percentis em ordem (p10 ≤ p50 ≤ p90);
  intervalo contém o ponto (`baixo ≤ ponto ≤ alto`).
- **Coerência:** partes ≤ todo; clientes únicos ≤ soma de clientes por item; variação = atual ÷ anterior − 1 refeita.
- **Benchmark:** número publicado antes, relatório de qualidade, valor conhecido do setor (citar a fonte).
- **Escala:** fração × percentual; centavos × reais; semanas × dias.

## 5. Vazamento e viés
| Pergunta | Como checar |
|---|---|
| Algum dado posterior à foto entrou na escolha, no treino ou nos atributos? | listar janelas de cada variável; colunas dependentes do futuro nulas no teste |
| A lista testada foi escolhida com a mesma regra, na janela da foto? | refazer a regra; reproduz a lista de hoje na janela de hoje |
| A régua está presente e foi mostrada, inclusive quando ganha? | linha da régua na tabela de resultados |
| Comparação justa? | taxa bruta × ajustada (padronização); faixas definidas antes da foto |
| A unidade do bootstrap é a independente? | cliente/loja, não a linha; semente fixa; mesma semente = mesmo intervalo |
| Quantas comparações? Correção ou aviso? | Holm/BH ou justificativa (ex.: todos os limites inferiores longe do zero) |
| Amostra pequena marcada? | n mínimo do config aplicado |
| Seleção/sobrevivência? | quem saiu da base antes da foto; população do modelo × população total |
| Linguagem causal sem experimento? | procurar "faz", "causa", "aumenta" no texto; trocar por associação + recomendação de A/B |
| Teto apresentado como promessa? | "até" e hipóteses escritas |

## Idempotência e reprodutibilidade
- Duas execuções seguidas: contagem + hash do conteúdo **ordenado pela chave** por tabela (a leitura não garante ordem).
- Somas de ponto flutuante em paralelo mudam no último bit de uma rodada para outra: somar em `DECIMAL` e voltar,
  em vez de arredondar (arredondar perto do degrau cai para lados diferentes).
- Semente no config; versões travadas (requirements + constraints).

## Veredito
| Veredito | Quando |
|---|---|
| APROVADO | todas as linhas OK ou EXPLICADA |
| APROVADO COM RESSALVAS | pendências que não mudam a decisão, listadas (decisão do Caio) |
| REPROVADO | qualquer FALHA em número que decide, ou checagem essencial impossível |
