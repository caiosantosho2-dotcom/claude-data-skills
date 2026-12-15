"""Conferência genérica: checagens -> tabela de validação -> código de saída.

Copiar para src/ do projeto (ex.: src/conferencia.py) e adaptar CHECAGENS. Rodar:
    python -m src.conferencia --config config.yaml --saida docs/validacao/<tema>.md

Princípios (skill /validar):
- Cada checagem tem esperado, obtido, diferença e status; nada de "bate" sem número.
- Outro caminho: SQL próprio, direto da fonte mais crua, sem as views/macros que geraram o número.
- Igualdade na precisão publicada (casas); tolerância só com motivo.
- Diferença só passa se estiver em conferencia.excecoes do config (com motivo e ID da decisão). Senão: FALHA.
- Sai com código 1 se houver FALHA (serve como etapa de pipeline).
- DuckDB com memory_limit e poucas threads; só resultados agregados vêm para o Python.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Callable

import duckdb
import yaml

OK, EXPLICADA, FALHA = "OK", "EXPLICADA", "FALHA"


@dataclass
class Linha:
    verificacao: str
    checagem: str            # "1 outro caminho" | "2 reconciliação" | "3 gabarito" | "4 sanity" | "5 vazamento"
    esperado: object
    obtido: object
    casas: int | None = None  # igualdade arredondada nestas casas; None = igualdade exata
    faixa: tuple | None = None  # sanity: (mínimo, máximo) em vez de esperado exato
    status: str = ""
    diferenca: object = ""
    explicacao: str = ""


@dataclass
class Contexto:
    con: duckdb.DuckDBPyConnection
    cfg: dict
    excecoes: list[dict] = field(default_factory=list)

    def um(self, sql: str, params: list | None = None):
        """Um valor só (uma linha, uma coluna)."""
        return self.con.execute(sql, params or []).fetchall()[0][0]


def igual(a, b, casas: int | None) -> bool:
    """Booleano nunca é igual a número; 7 == 7.0; com casas, compara arredondado."""
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, (int, float, Decimal)) and isinstance(b, (int, float, Decimal)):
        if casas is None:
            return Decimal(str(a)) == Decimal(str(b))
        return round(Decimal(str(a)), casas) == round(Decimal(str(b)), casas)
    return a == b


def conferencia_cfg(cfg: dict) -> dict:
    """Seção de conferência: na raiz (projeto sem lakehouse) ou em gold.conferencia (skills /lakehouse e /metricas)."""
    return cfg.get("conferencia") or cfg.get("gold", {}).get("conferencia") or {}


def explicada(verificacao: str, excecoes: list[dict]) -> str | None:
    for e in excecoes:
        if e.get("verificacao") == verificacao:
            return f"{e.get('decisao', '?')}: {e['motivo']}"
    return None


def classificar(linha: Linha, excecoes: list[dict]) -> Linha:
    if linha.faixa is not None:
        lo, hi = linha.faixa
        ok = linha.obtido is not None and lo <= linha.obtido <= hi
        linha.esperado = f"{lo} a {hi}"
        linha.diferenca = "dentro" if ok else "fora"
    else:
        ok = igual(linha.esperado, linha.obtido, linha.casas)
        try:
            linha.diferenca = Decimal(str(linha.obtido)) - Decimal(str(linha.esperado))
        except Exception:
            linha.diferenca = "" if ok else "diferente"
    if ok:
        linha.status = OK
    elif (motivo := explicada(linha.verificacao, excecoes)):
        linha.status, linha.explicacao = EXPLICADA, motivo
    else:
        linha.status = FALHA
        linha.explicacao = linha.explicacao or "sem explicação registrada"
    return linha


# --- Checagens do projeto (adaptar) --------------------------------------------------------------
# Cada função recebe o Contexto e devolve uma lista de Linha. Escreva o SQL aqui ou em sql/conferencia/*.sql.

def gabaritos(ctx: Contexto) -> list[Linha]:
    """Caminho 2: cada gabarito do config recalculado por SQL próprio direto da fonte."""
    sql_por_nome: dict[str, str] = {
        # "ticket_medio_base": "SELECT SUM(valor) / COUNT(DISTINCT compra_id) FROM limpo WHERE ...",
    }
    linhas = []
    for g in conferencia_cfg(ctx.cfg).get("gabaritos", []):
        sql = sql_por_nome.get(g["nome"])
        obtido = ctx.um(sql) if sql else None
        linhas.append(Linha(g["nome"], "3 gabarito", g["valor"], obtido, casas=g.get("casas")))
    return linhas


def reconciliacao(ctx: Contexto) -> list[Linha]:
    """Bruto = limpo + rejeitados (linhas e valor)."""
    return [
        # Linha("linhas: bruto = limpo + rejeitados (vendas)", "2 reconciliação",
        #       ctx.um("SELECT COUNT(*) FROM bruto"),
        #       ctx.um("SELECT (SELECT COUNT(*) FROM limpo) + (SELECT COUNT(*) FROM rejeitados)")),
    ]


def sanity(ctx: Contexto) -> list[Linha]:
    """Ordens de grandeza e sinais; faixas no config (conferencia.faixas)."""
    return [
        # Linha("ticket médio em faixa plausível", "4 sanity", None, ctx.um("SELECT ..."), faixa=(5, 200)),
    ]


CHECAGENS: list[Callable[[Contexto], list[Linha]]] = [reconciliacao, gabaritos, sanity]


# --- Execução ------------------------------------------------------------------------------------

def tabela_md(linhas: list[Linha]) -> str:
    cab = "| # | Verificação | Checagem | Esperado | Obtido | Diferença | Status | Explicação |\n"
    cab += "|---:|---|---|---:|---:|---:|---|---|\n"
    corpo = "".join(
        f"| {i} | {l.verificacao} | {l.checagem} | {l.esperado} | {l.obtido} | {l.diferenca} | {l.status} | {l.explicacao} |\n"
        for i, l in enumerate(linhas, 1))
    return cab + corpo


def veredito(linhas: list[Linha]) -> str:
    if any(l.status == FALHA for l in linhas):
        return "REPROVADO"
    return "APROVADO"   # "APROVADO COM RESSALVAS" é decisão humana, escrita no relatório


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Conferência por outro caminho, reconciliação, gabarito e sanity check.")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--saida", help="arquivo .md para gravar a tabela (opcional)")
    args = ap.parse_args(argv)

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    duck = cfg.get("duckdb", {})
    con = duckdb.connect()
    con.execute(f"SET memory_limit = '{duck.get('memory_limit', '1GB')}'")
    con.execute(f"SET threads = {int(duck.get('threads', 2))}")
    # Registrar aqui as views das tabelas (Delta como tabela, nunca pelos .parquet da pasta).

    ctx = Contexto(con, cfg, conferencia_cfg(cfg).get("excecoes", []))
    linhas = [classificar(l, ctx.excecoes) for checar in CHECAGENS for l in checar(ctx)]
    texto = tabela_md(linhas) + f"\n**Veredito:** {veredito(linhas)}\n"
    print(texto)
    if args.saida:
        Path(args.saida).write_text(texto, encoding="utf-8")
    falhas = sum(l.status == FALHA for l in linhas)
    print(f"{len(linhas)} verificações: {len(linhas) - falhas} OK/EXPLICADA, {falhas} FALHA")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
