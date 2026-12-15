# Decisões de arquitetura — NOME_DO_PROJETO

<!-- Modelo da skill /lakehouse. Origem: estrutura de C:\Dashboard_Lakehouse\docs\decisoes_arquitetura_lakehouse.md
(commit 6a3b3c8). Formato ADR: o que foi decidido, por quê e o que fica em aberto. Mudou uma decisão? Não apague:
marque "substituída pela X" e escreva a nova. Prefixos sugeridos: L (lakehouse), B (bronze), F (ferramentas),
S (silver), G (gold), P (pendência decidida), A (ajuste a partir do gabarito). -->

## Índice das decisões

| Código | Título | Em uma linha |
|---|---|---|
| L1 | Delta Lake em todas as camadas | Transações, versões e esquema garantido em bronze, silver e gold. |

---

## To-do e pendências (atualizado em DD/MM/AAAA)
**A fazer (na ordem):**
- [ ] Perfil da bronze (/perfil)
- [ ] Regras da silver a partir do perfil

**Decisões pendentes:**
- ...

---

## L1. Delta Lake em todas as camadas (DD/MM/AAAA)
- **Decisão:** bronze, silver e gold gravadas em Delta (`deltalake` para gravar; `DeltaTable` → DuckDB para ler).
- **Por quê:** sem formato de tabela é um data lake em camadas, não um lakehouse. O Delta dá transação (grava inteiro
  ou nada), histórico de versões e esquema garantido.
- **Retenção:** versões dos últimos 30 dias; as mais antigas saem com `vacuum`.

## Bronze

### B1. TÍTULO (DD/MM/AAAA)
- **Decisão:** ...
- **Por quê:** ...

### Decisões tomadas na construção da fase 1 (DD/MM/AAAA)
> Tomadas pelo Claude seguindo a spec. Revisar.
- **B2. TÍTULO:** decisão + porquê + número que comprova.

## Silver

### S1. Regras da silver a partir do perfil da bronze (DD/MM/AAAA)
| # | Regra | Linhas (bronze) | Ação |
|---|---|---|---|
| S1.1 | `quantity = 0` | N | rejeitar, motivo `quantity_zero` |

**Conta que a silver tem que fechar:** bronze N = clean N1 + rejeitadas N2 (x,xx%).

## Gold

### G1. TÍTULO (DD/MM/AAAA)
- **Decisão:** ...
- **Por quê:** ...
