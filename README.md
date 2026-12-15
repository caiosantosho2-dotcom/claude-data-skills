# Skills de análise de dados para o Claude Code

Seis skills reutilizáveis, extraídas de um projeto real (lakehouse medalhão local com DuckDB e Delta Lake).
Cada uma é chamada sozinha com `/nome`, quando você quiser. Nenhuma chama outra: cada skill confere se as
etapas anteriores foram feitas e, se faltar alguma, avisa e sugere qual rodar antes.

| Skill | Para quê |
|---|---|
| `/perfil` | Conhecer a base antes de limpar: grão e chave provados, cobertura, nulos, negativos, outliers, órfãos e significado de negócio. Termina nas regras candidatas. |
| `/limpeza` | Aplicar as regras aprovadas: tipos explícitos, rejeitados com `_regra` e `_motivo`, limite de rejeição, reconciliação bruto = limpo + rejeitado. |
| `/analise` | Análise para decisão: decisão primeiro, uma definição por métrica, exploratória antes de modelo, regra simples como régua, margem de erro e o "e daí?". |
| `/validar` | Conferir números: outro caminho, reconciliação, gabarito congelado, sanity check de negócio, vazamento e viés. |
| `/lakehouse` | Montar camadas bronze / silver / gold em Delta Lake com DuckDB, com pipeline por etapas e controles. |
| `/metricas` | Camada de métricas de painel: uma definição por métrica, razões por macro, exportação validada por contratos. |

Ordem recomendada: `/perfil` → `/limpeza` → `/analise` → `/validar`. `/lakehouse` e `/metricas` entram quando o
projeto precisa de camadas ou de painel.

Cada skill tem `SKILL.md` (o passo a passo), `modelos/` (código e relatórios para copiar) e `referencias/`
(detalhe e armadilhas aprendidas, lido só quando precisa).

## Instalar
Clonar dentro de `~/.claude/skills/` (no Windows, `C:\Users\<usuario>\.claude\skills\`).
