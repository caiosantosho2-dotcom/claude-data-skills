"""Perfil automático por coluna, com pouca memória (modelo da skill /perfil).

Copie para `scripts/perfil.py` do projeto e rode pelo PowerShell, com o venv ativo:

    python scripts/perfil.py data/raw/vendas.csv --tabela vendas
    python scripts/perfil.py data/raw/vendas.csv --tabela vendas --chave order_id,item_id --saida docs/perfil_auto_vendas.md
    python scripts/perfil.py lake/bronze/vendas --formato delta --tabela vendas

O que faz:
- lê TUDO como texto (o tipo é inferido medindo, não presumido);
- uma consulta de agregação por coluna (nunca carrega a tabela no pandas);
- prova a chave, se informada: linhas = distintos e 0 nulos;
- imprime Markdown pronto para colar no docs/perfil_<base>.md (ou grava com --saida).

Só lê. Não grava nada nos dados. Limites do DuckDB vêm do config.yaml (seção duckdb), se existir.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb

PADRAO_MEMORIA = "1GB"
PADRAO_THREADS = 2


def conectar(config: str | None) -> duckdb.DuckDBPyConnection:
    memoria, threads = PADRAO_MEMORIA, PADRAO_THREADS
    if config and Path(config).exists():
        import yaml  # só se houver config

        with open(config, encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        memoria = cfg.get("duckdb", {}).get("memory_limit", memoria)
        threads = cfg.get("duckdb", {}).get("threads", threads)
    con = duckdb.connect()
    con.execute(f"SET memory_limit = '{memoria}'")
    con.execute(f"SET threads = {int(threads)}")
    con.execute("SET enable_progress_bar = false")  # trava notebook no VS Code e polui o terminal
    return con


def q(nome: str) -> str:
    return '"' + nome.replace('"', '""') + '"'


def registrar_origem(con, caminho: str, formato: str, tabela: str) -> None:
    """Cria a view `tabela` com todas as colunas como texto."""
    lit = "'" + caminho.replace("\\", "/").replace("'", "''") + "'"
    if formato == "csv":
        con.execute(f"CREATE VIEW {q(tabela)} AS SELECT * FROM read_csv({lit}, all_varchar = true, header = true)")
        return
    if formato == "parquet":
        rel = f"read_parquet({lit})"
    elif formato == "delta":
        from deltalake import DeltaTable  # lê pelo _delta_log, nunca pelos .parquet da pasta

        con.register("__ds", DeltaTable(caminho).to_pyarrow_dataset())
        rel = "__ds"
    else:
        raise SystemExit(f"formato desconhecido: {formato}")
    colunas = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM {rel}").fetchall()]
    texto = ", ".join(f"CAST({q(c)} AS VARCHAR) AS {q(c)}" for c in colunas)
    con.execute(f"CREATE VIEW {q(tabela)} AS SELECT {texto} FROM {rel}")


def perfil_coluna(con, tabela: str, coluna: str, total: int) -> dict:
    c = q(coluna)
    t = f"NULLIF(TRIM({c}), '')"
    num = f"TRY_CAST({t} AS DOUBLE)"  # só para medir; o tipo final (DECIMAL p/ dinheiro) é decidido na limpeza
    sql = f"""
        SELECT
          count(*) FILTER (WHERE {c} IS NULL)                              AS nulos,
          count(*) FILTER (WHERE {c} IS NOT NULL AND TRIM({c}) = '')       AS vazios,
          count(*) FILTER (WHERE {c} IS NOT NULL AND {c} <> TRIM({c}))     AS com_espaco,
          approx_count_distinct({c})                                       AS distintos_aprox,
          count(*) FILTER (WHERE {t} IS NOT NULL AND {num} IS NOT NULL)    AS numericos,
          count(*) FILTER (WHERE {t} IS NOT NULL AND TRY_CAST({t} AS DATE) IS NOT NULL) AS datas,
          count(*) FILTER (WHERE {num} < 0)                                AS negativos,
          count(*) FILTER (WHERE {num} = 0)                                AS zeros,
          min({num}) AS min_num, max({num}) AS max_num,
          quantile_cont({num}, 0.01) AS p01, quantile_cont({num}, 0.5) AS p50, quantile_cont({num}, 0.99) AS p99,
          min({t}) AS min_txt, max({t}) AS max_txt,
          min(length({t})) AS len_min, max(length({t})) AS len_max
        FROM {q(tabela)}
    """
    cur = con.execute(sql)
    nomes = [d[0] for d in cur.description]
    r = dict(zip(nomes, cur.fetchall()[0]))
    preenchidos = total - r["nulos"] - r["vazios"]
    r["pct_num"] = r["numericos"] / preenchidos if preenchidos else 0.0
    r["pct_data"] = r["datas"] / preenchidos if preenchidos else 0.0
    r["tipo_inferido"] = (
        "vazio" if preenchidos == 0
        else "número" if r["pct_num"] == 1
        else "data" if r["pct_data"] == 1
        else f"texto ({r['pct_num']:.1%} numérico: ver os que não convertem)" if r["pct_num"] > 0.5
        else "texto"
    )
    top = con.execute(
        f"SELECT {c} AS v, count(*) AS n FROM {q(tabela)} GROUP BY 1 ORDER BY n DESC LIMIT 5").fetchall()
    r["top"] = "; ".join(f"{v!r}: {n:,}" for v, n in top)
    return r


def provar_chave(con, tabela: str, chave: list[str], total: int) -> str:
    cols = ", ".join(q(k) for k in chave)
    nulos = con.execute(
        f"SELECT count(*) FROM {q(tabela)} WHERE " + " OR ".join(f"NULLIF(TRIM({q(k)}), '') IS NULL" for k in chave)
    ).fetchall()[0][0]
    distintos = con.execute(f"SELECT count(*) FROM (SELECT DISTINCT {cols} FROM {q(tabela)})").fetchall()[0][0]
    ok = "✅" if distintos == total and nulos == 0 else "❌"
    return (f"Chave `{', '.join(chave)}`: linhas {total:,} · distintos {distintos:,} · "
            f"diferença {total - distintos:,} · nulos {nulos:,} {ok}")


def fmt(v) -> str:
    if v is None:
        return "–"
    if isinstance(v, float):
        return f"{v:,.4g}"
    if isinstance(v, int):
        return f"{v:,}"
    return str(v).replace("|", "\\|")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Perfil automático por coluna (só leitura).")
    p.add_argument("caminho")
    p.add_argument("--tabela", required=True, help="nome da tabela no relatório")
    p.add_argument("--formato", default="csv", choices=["csv", "parquet", "delta"])
    p.add_argument("--chave", default="", help="colunas da chave, separadas por vírgula")
    p.add_argument("--config", default="config.yaml")
    p.add_argument("--saida", default="", help="arquivo .md para gravar (opcional)")
    a = p.parse_args(argv)

    con = conectar(a.config)
    registrar_origem(con, a.caminho, a.formato, a.tabela)
    total = con.execute(f"SELECT count(*) FROM {q(a.tabela)}").fetchall()[0][0]
    colunas = [r[0] for r in con.execute(f"DESCRIBE {q(a.tabela)}").fetchall()]

    linhas = [f"## Perfil automático: `{a.tabela}`", "", f"Origem: `{a.caminho}` ({a.formato}) · **{total:,} linhas** · "
              f"{len(colunas)} colunas · lido como texto", ""]
    if a.chave:
        linhas += [provar_chave(con, a.tabela, [k.strip() for k in a.chave.split(",")], total), ""]
    linhas += ["| coluna | tipo inferido | nulos | vazios | espaço extra | distintos (aprox.) | mín | máx | "
               "negativos | zeros | p01 | p50 | p99 | compr. | top 5 |",
               "|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---|---|"]
    for col in colunas:  # uma coluna por vez: pouca memória
        r = perfil_coluna(con, a.tabela, col, total)
        numerica = r["pct_num"] > 0.9
        mn = r["min_num"] if numerica else r["min_txt"]
        mx = r["max_num"] if numerica else r["max_txt"]
        linhas.append("| " + " | ".join([
            f"`{col}`", r["tipo_inferido"], fmt(r["nulos"]), fmt(r["vazios"]), fmt(r["com_espaco"]),
            fmt(r["distintos_aprox"]), fmt(mn), fmt(mx),
            fmt(r["negativos"] if numerica else None), fmt(r["zeros"] if numerica else None),
            fmt(r["p01"] if numerica else None), fmt(r["p50"] if numerica else None), fmt(r["p99"] if numerica else None),
            f"{fmt(r['len_min'])}–{fmt(r['len_max'])}", fmt(r["top"]),
        ]) + " |")
    linhas += ["", "Distintos são aproximados (approx_count_distinct). Para chave, use --chave (contagem exata)."]
    texto = "\n".join(linhas)

    sys.stdout.reconfigure(encoding="utf-8")
    print(texto)
    if a.saida:
        Path(a.saida).parent.mkdir(parents=True, exist_ok=True)
        Path(a.saida).write_text(texto + "\n", encoding="utf-8")
        print(f"\ngravado em {a.saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
