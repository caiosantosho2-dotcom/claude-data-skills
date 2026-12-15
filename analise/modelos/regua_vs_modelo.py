"""Régua (regra simples) x modelo, validados do jeito que a decisão usa: corte no tempo e capacidade N.

Copiar para src/ do projeto e adaptar. Lê do DuckDB só o necessário (uma linha por unidade independente,
já agregada), nunca a tabela grande inteira. Parâmetros e semente vêm do config.yaml.

Ideia:
- Para cada foto de teste T (ex.: duas fotos antigas), monta as variáveis com dados ATÉ T e o rótulo com dados DEPOIS.
- Ordena a população pela régua e pelo modelo; pega os N primeiros (a restrição da decisão).
- Mede na métrica da decisão (acerto nos N, valor capturado nos N), na média das fotos.
- O intervalo de 95% da diferença sai de um bootstrap por unidade independente, com semente fixa.

Se uma ordem tenta responder a duas perguntas (ex.: risco x valor), separe em dois objetivos, cada um comparado
com a régua na SUA métrica. Uma ordem só costuma perder nas duas.
"""
from __future__ import annotations

from dataclasses import dataclass

import duckdb
import pandas as pd


@dataclass(frozen=True)
class Objetivo:
    nome: str             # ex.: "eventos" ou "valor"
    coluna_ordem: str     # coluna usada para ordenar no método
    metrica: str          # "precisao" ou "valor_capturado"


def conectar(memoria: str = "1GB", threads: int = 2) -> duckdb.DuckDBPyConnection:
    """DuckDB com limite de memória e poucas threads (notebook com pouca memória)."""
    con = duckdb.connect()
    con.execute(f"SET memory_limit = '{memoria}'")
    con.execute(f"SET threads = {threads}")
    return con


def top_n(df: pd.DataFrame, coluna: str, n: int, desempate: list[str]) -> pd.DataFrame:
    """N primeiros por `coluna` decrescente, com desempate explícito e determinístico."""
    return df.sort_values([coluna, *desempate], ascending=[False] + [True] * len(desempate)).head(n)


def medir(sel: pd.DataFrame, metrica: str, total_valor_eventos: float) -> dict:
    """Métrica da decisão nos N selecionados. Nenhum evento entre os N vale zero, não nulo."""
    if metrica == "precisao":
        return {"precisao": float(sel["evento"].mean()) if len(sel) else 0.0}
    valor = float(sel.loc[sel["evento"] == 1, "valor_ate_foto"].sum())
    return {"valor_capturado": valor,
            "fracao_valor": valor / total_valor_eventos if total_valor_eventos else 0.0}


def comparar(df: pd.DataFrame, objetivos: list[Objetivo], coluna_regua: str,
             capacidades: list[int], chave: str) -> pd.DataFrame:
    """df: uma linha por unidade x foto, com colunas foto, <chave>, evento (0/1), valor_ate_foto,
    a coluna da régua e as colunas de ordem do modelo. Tudo calculado com dados até a foto."""
    linhas = []
    for foto, d in df.groupby("foto"):
        total = float(d.loc[d["evento"] == 1, "valor_ate_foto"].sum())
        for obj in objetivos:
            for n in capacidades:
                for metodo, col in (("modelo", obj.coluna_ordem), ("regua", coluna_regua)):
                    sel = top_n(d, col, n, desempate=[chave])
                    linhas.append({"foto": foto, "objetivo": obj.nome, "n": n, "metodo": metodo,
                                   **medir(sel, obj.metrica, total)})
    res = pd.DataFrame(linhas)
    # média das fotos: o número que vai para o relatório (mostrar também por foto no anexo)
    return res.groupby(["objetivo", "n", "metodo"], as_index=False).mean(numeric_only=True)


def calibracao(df: pd.DataFrame, coluna_prob: str, capacidades: list[int], chave: str) -> pd.DataFrame:
    """Eventos esperados (soma das probabilidades) x reais nos N primeiros: o modelo superestima no topo?"""
    linhas = []
    for foto, d in df.groupby("foto"):
        for n in capacidades:
            sel = top_n(d, coluna_prob, n, desempate=[chave])
            linhas.append({"foto": foto, "n": n, "esperados": sel[coluna_prob].sum(), "reais": sel["evento"].sum()})
    return pd.DataFrame(linhas).groupby("n", as_index=False).mean(numeric_only=True)


if __name__ == "__main__":
    # Exemplo de uso (adaptar): a consulta devolve só uma linha por cliente x foto.
    # con = conectar(cfg["duckdb"]["memory_limit"], cfg["duckdb"]["threads"])
    # df = con.execute(open("sql/analise/base_teste.sql").read()).df()
    # res = comparar(df, [Objetivo("eventos", "probabilidade", "precisao"),
    #                     Objetivo("valor", "prob_x_valor", "valor_capturado")],
    #                coluna_regua="semanas_sem_comprar", capacidades=cfg["capacidades"], chave="cliente_id")
    # print(res.to_string(index=False))   # mostrar o número; e onde a régua ganha, dizer
    pass
