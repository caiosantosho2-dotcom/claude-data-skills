---
name: analise
description: Conduz uma análise de dados para decisão com método fixo - decisão primeiro, dicionário de métricas com uma definição cada, exploratória antes de modelo, regra simples como régua, validação do jeito que vai ser usada, tamanho de efeito e o "e daí?" no fim. Use quando o Caio disser "vamos analisar", "quero entender por que", "qual segmento/departamento/cliente priorizar", "monta a análise de", "esse modelo funciona?", "vale a pena fazer X?", "quanto isso vale?", ou quando já houver uma base limpa para analisar.
---

# /analise — análise de dados para decisão

## Objetivo
Transformar uma base limpa numa resposta que muda uma ação: quem decide, o que faz, quanto vale e com que margem de erro. O método é o do CLAUDE.md global (itens 1, 4, 5, 6, 7 e 8); esta skill só o põe em ordem.

## Quando usar / quando não usar
- **Usar:** pergunta de negócio sobre uma base já limpa (perfil e limpeza feitos); comparação entre grupos, métodos ou períodos; modelo que precisa provar que vale mais que uma regra simples; bloco novo de painel que recomenda uma ação.
- **Não usar:** para perfilar ou limpar a base, para só conferir números prontos ou para montar camadas e tabelas de métricas. Se a base nunca foi perfilada, avise e confirme grão e nulos das colunas usadas antes de analisar.

## Antes de começar (etapas anteriores)
Esta skill **não chama** outra skill. Ela **confere** se as etapas anteriores foram feitas. Se faltar alguma, **avisa o Caio e sugere qual rodar antes**. Se ele decidir seguir mesmo assim, siga e registre a limitação no relatório e no documento de decisões.

| Confere | Como | Se faltar |
|---|---|---|
| Perfil feito | existe `docs/perfil_<base>.md` | sugerir `/perfil` antes |
| Base limpa e reconciliada | existe `docs/limpeza_<base>.md` com bruto = limpo + rejeitado | sugerir `/limpeza` antes |
| Decisão clara | quem decide e qual ação muda | perguntar ao Caio (PARADA 1) |

## Entradas
- `CLAUDE.md` do projeto e o **documento de decisões** (ler antes; o que divergir daqui, vale o projeto).
- `docs/perfil_<base>.md` e `docs/limpeza_<base>.md` (grão, cobertura, regras e rejeitados).
- `config.yaml` (só a seção de parâmetros da análise: janelas, limiares, semente). Nunca ler `.env`/segredos.
- Dicionário de métricas existente (`docs/metricas.md` ou equivalente), se houver.

## Passo a passo

1. **Decisão primeiro.** Preencher a ficha da decisão (`modelos/analise_tema.md`, seção 1): pergunta, **quem decide**, **qual ação muda** conforme o resultado, **restrição** (capacidade de contato, orçamento, N campanhas, atenção limitada), horizonte e o que seria "sucesso".
   - **PARADA 1:** se quem decide ou a ação que muda não estiverem claros, **parar e perguntar ao Caio**. Sem decisão, não abrir dados.
2. **Reler o que já se sabe da base:** grão, janela de dados (última semana/mês **completo**), cobertura (ex.: demografia só para parte dos clientes), filtros de universo, unidade independente (cliente, loja). Anotar no relatório; não refazer o perfil.
3. **Dicionário de métricas** (`modelos/metricas.md`): para cada métrica usada, nome, definição única, fórmula, grão, filtro/universo, janela, unidade, onde é calculada. Procurar homônimos (mesmo nome, duas contas) no projeto antes de criar: ver `referencias/armadilhas.md`, seção "Métricas".
   - **PARADA 2:** apresentar o dicionário + plano da análise (hipóteses, cortes, régua, validação, o que vai para o relatório). Esperar aprovação.
4. **Exploratória antes de modelo** (`modelos/exploratoria.sql`): distribuição (percentis, não só média), n por grupo, evolução no tempo, sazonalidade, concentração (quanto os top X% respondem), correlação entre as variáveis candidatas. Marcar amostra pequena (n mínimo vem do config).
5. **Régua antes de modelo.** Definir a **regra simples** (ex.: "mais tempo sem comprar", "maior gasto", "ano anterior", "média de todos") e medi-la na mesma métrica de sucesso. O modelo só entra se for preciso, e tem de ganhar da régua **na métrica da decisão**, não numa métrica de conveniência.
6. **Validar do jeito que vai ser usado** (`modelos/regua_vs_modelo.py`): corte no tempo (escolher/treinar só com dado até a foto; medir depois), unidade independente, mesma restrição da decisão (ex.: precisão nos N primeiros, não AUC geral). Nada posterior à foto, inclusive atributos (segmento, ranking, lista de pares) calculados depois. Ver `referencias/metodo.md`.
7. **Comparação justa e margem de erro.** Toda comparação usada como prova (grupo × grupo, modelo × régua, período × período) → intervalo de 95% por bootstrap pela unidade independente (ex.: cliente, não linha), semente no config, correção para comparações múltiplas (Holm) e leitura pelo zero (o intervalo cruza zero = sem diferença comprovada). Controlar confusão (padronização direta por faixa de atividade: `modelos/padronizacao_direta.sql`).
8. **Tamanho do efeito** sempre junto do p/intervalo: diferença em pp, razão, US$, e o **limite inferior** como cenário de planejamento. Significativo não é relevante.
9. **Correlação não é causa.** Estudo observacional mostra associação. Se a pergunta é "a ação funciona?", recomendar teste com grupo de controle (A/B, holdout). Valor potencial é **teto**, não promessa.
10. **Resultado contrário ao esperado:** registrar sem forçar, explicar o porquê com números e levar ao Caio (ex.: a ordem que mistura duas perguntas perde da régua; ver armadilhas).
    - **PARADA 3:** mostrar resultados + leitura honesta antes de escrever o "e daí?" final, quando houver escolha de negócio (limiar, lista de exclusão, objetivo).
11. **"E daí?"** (seção final do relatório): **conclusão** (1 frase), **ação recomendada** (quem faz o quê, com qual restrição), **impacto estimado com faixa** (pessimista = limite inferior), **limitações** (causalidade, cobertura, uma foto só, custo/margem ausentes, confusão residual).
12. **Registrar decisões** no documento de decisões do projeto (`### <ID>. Título (data)` + porquê).

## Pontos de parada (resumo)
| # | Quando | O que o Caio aprova |
|---|---|---|
| 1 | antes de abrir os dados | decisão, decisor, ação, restrição |
| 2 | antes de calcular | dicionário de métricas e plano |
| 3 | antes do "e daí?" | leitura dos resultados e escolhas de negócio |

## Saídas
- `docs/analise_<tema>.md` — relatório (modelo em `modelos/analise_tema.md`).
- `docs/metricas.md` (ou o dicionário que o projeto já usa) — criado ou atualizado, sem duplicar definição.
- SQL/Python da análise nas pastas do projeto (`sql/`, `src/` ou `notebooks/`), com parâmetros no `config.yaml` e semente fixa.
- Entradas novas no documento de decisões.

## Ambiente
Seguir o CLAUDE.md global (Windows/PowerShell, venv, DuckDB pelo Python com `memory_limit` e poucas threads, nada de tabela grande inteira no pandas: agregar no DuckDB e trazer só o resultado). Instruções ao Caio como comandos PowerShell com uma frase de porquê. Testes só no fim da tarefa.

## Checklist final
- [ ] Decisão, decisor, ação e restrição escritos no topo do relatório.
- [ ] Cada métrica com **uma** definição no dicionário; nenhum homônimo com conta diferente.
- [ ] Janela fechada (último período completo) e universo/filtros declarados.
- [ ] Exploratória feita e mostrada antes de qualquer modelo.
- [ ] Régua simples medida na mesma métrica; o resultado aparece mesmo quando a régua ganha.
- [ ] Validação no tempo, sem dado posterior à foto; unidade independente respeitada.
- [ ] Comparações com intervalo de 95% (bootstrap pela unidade independente); correção de múltiplas comparações ou aviso.
- [ ] Tamanho do efeito e n em todo número de comparação.
- [ ] "E daí?" com conclusão, ação, impacto com faixa e limitações (incluindo a causal).
- [ ] Decisões novas registradas no documento de decisões.


## Referências (ler quando precisar)
- `referencias/metodo.md` — validação no tempo, régua, padronização, efeito, como ler e escrever.
- `referencias/armadilhas.md` — erros reais transformados em regras genéricas.
