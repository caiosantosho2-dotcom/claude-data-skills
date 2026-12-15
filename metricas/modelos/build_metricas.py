"""Gold: `python -m src.gold.build` (base comum + métricas; modelos, se houver).

Modelo da skill /metricas. Origem: C:\\Dashboard_Lakehouse\\src\\gold\\build.py (commit 6a3b3c8), decisões G12, G14,
G24-G29, G33. Copiar para src/gold/build.py.
O que adaptar:
- METRICAS: a ordem, o tipo e o GRÃO de cada SQL de sql/gold/metrics/ (o único lugar onde isso é declarado);
- LIBERAR: auxiliares que saem da memória depois do último uso;
- MATERIALIZAR: views da base comum lidas muitas vezes (viram TEMP TABLE);
- ETAPAS: acrescente "modelos" (antes de "metricas") se a gold tiver modelos estatísticos (/analise); cada etapa roda
  num processo próprio pela linha de comando.
Do config: gold.fontes (view -> tabela da silver), gold.fonte_principal, gold.metricas.periodos e
gold.metricas.variaveis.

Lake: lake/gold/metrics/<nome> (Delta, overwrite = versão nova) e lake/gold/_controle_gold (append). Uma falha para a
execução: as tabelas já gravadas ficam, as seguintes continuam na versão anterior; o controle registra o que houve.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ETAPAS = ["metricas"]          # ex.: ["modelos", "metricas"]


# ---------------------------------------------------------------- linha de comando (parte leve, G33)
# Vem ANTES dos imports pesados: sem --etapa, este processo só abre um processo por etapa e espera, sem carregar
# DuckDB, pandas nem scikit-learn (no projeto de origem: orquestrador com 16 MB em vez de 173 MB).

def executar_em_processos(config: str | None) -> int:
    """Cada etapa num processo Python novo, em sequência: a memória da anterior volta ao sistema antes da próxima."""
    for etapa in ETAPAS:
        comando = [sys.executable, "-m", "src.gold.build", "--etapa", etapa]
        if config:
            comando += ["--config", str(Path(config).resolve())]
        print(f"\n=== gold: etapa {etapa} (processo próprio) ===", flush=True)
        if subprocess.run(comando, cwd=Path(__file__).resolve().parents[2]).returncode != 0:
            print(f"A etapa {etapa} terminou com erro: as etapas seguintes não rodaram.")
            return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reconstrói a gold a partir da silver.")
    parser.add_argument("--config", help="caminho do config.yaml (padrão: config.yaml da raiz)")
    parser.add_argument("--etapa", choices=["tudo", *ETAPAS], default="tudo",
                        help="uma etapa neste processo, ou tudo (padrão: cada etapa num processo próprio)")
    args = parser.parse_args(argv)
    if args.etapa == "tudo":
        return executar_em_processos(args.config)
    from src.gold import build  # o módulo completo (imports pesados) só quando uma etapa roda aqui
    return build.executar(build.carregar_config(args.config), args.etapa)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())


# ---------------------------------------------------------------- construção da gold
import time  # noqa: E402
from datetime import datetime  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

import pyarrow as pa  # noqa: E402
from deltalake import DeltaTable, write_deltalake  # noqa: E402

from src.comum import RAIZ, caminho_tabela, carregar_config, conectar_duckdb, eh_delta, registrar_delta  # noqa: E402

CONTROLE = "_controle_gold"
BASE_SQL = RAIZ / "sql" / "gold" / "base"
METRICS_SQL = RAIZ / "sql" / "gold" / "metrics"
MACROS_SQL = RAIZ / "sql" / "gold" / "metricas.sql"
MATERIALIZAR: set[str] = set()   # ex.: {"customer_week"}: view da base lida muitas vezes vira TEMP TABLE

# Ordem de execução, tipo e grão. Cada nome é um arquivo de sql/gold/metrics/. Tipos:
#   tabela      -> tabela temporária na conexão, grão conferido e gravada em lake/gold/metrics/<nome>
#   auxiliar    -> tabela temporária (nome com "_"), não gravada
#   view        -> view auxiliar (nome com "_"), não gravada
#   por_periodo -> a consulta roda um período por vez (SET VARIABLE periodo) e as partes se juntam; gravada
#   checagem    -> devolve um problema por linha; qualquer linha para a gold (nada mais é gravado)
METRICAS: list[tuple[str, str, tuple[str, ...]]] = [
    ("_item", "auxiliar", ()),
    ("dim_period", "tabela", ("period",)),
    ("kpi_period", "tabela", ("period", "category")),
    ("_check_kpi", "checagem", ()),
]
GRAVADAS = ("tabela", "por_periodo")
# Auxiliares que saem da memória depois do passo que as usa por último (máquina com pouca RAM).
LIBERAR = {"kpi_period": ["_item"]}


def esquema_controle(fuso: str) -> pa.Schema:
    return pa.schema([
        ("tabela", pa.string()),
        ("etapa", pa.string()),
        ("processado_em", pa.timestamp("us", tz=fuso)),
        ("versao_fonte", pa.int64()),     # versão Delta da fonte principal lida: a exportação recusa gold antiga
        ("linhas", pa.int64()),
        ("segundos", pa.float64()),
        ("status", pa.string()),
        ("mensagem", pa.string()),
    ])


def tipo_sql(valor) -> str:
    if isinstance(valor, bool):
        return "BOOLEAN"
    if isinstance(valor, int):
        return "BIGINT"
    if isinstance(valor, float):
        return "DOUBLE"
    if isinstance(valor, list):
        return "VARCHAR[]"
    return "VARCHAR"


def configurar_metricas(con, cfg: dict) -> None:
    """Parâmetros de gold.metricas como variáveis e tabelas pequenas na conexão: nenhum número de regra fica no SQL."""
    m = cfg["gold"]["metricas"]
    periodos = m["periodos"]
    if sum(p["dias"] is None for p in periodos) != 1:
        raise ValueError("gold.metricas.periodos precisa de exatamente um período sem tamanho (a base inteira)")
    con.register("config_period", pa.table({
        "period": [p["periodo"] for p in periodos],
        "position": pa.array(range(1, len(periodos) + 1), pa.int32()),
        "days": pa.array([p["dias"] for p in periodos], pa.int32())}))
    for nome, valor in (m.get("variaveis") or {}).items():
        con.execute(f"SET VARIABLE {nome} = ?::{tipo_sql(valor)}", [valor])


def preparar_conexao(cfg: dict):
    """Conexão com as fontes da silver registradas, a base comum criada em ordem (prefixo numérico do arquivo), as
    macros e os parâmetros das métricas."""
    con = conectar_duckdb(cfg)
    for nome, tabela in cfg["gold"]["fontes"].items():
        registrar_delta(con, nome, caminho_tabela(cfg, "silver", tabela))
    for arquivo in sorted(BASE_SQL.glob("*.sql")):
        nome = arquivo.stem.split("_", 1)[1]
        tipo = "TEMP TABLE" if nome in MATERIALIZAR else "VIEW"
        con.execute(f"CREATE OR REPLACE {tipo} {nome} AS {arquivo.read_text(encoding='utf-8')}")
    con.execute(MACROS_SQL.read_text(encoding="utf-8"))
    configurar_metricas(con, cfg)
    return con


def conferir_grao(con, nome: str, grao: tuple[str, ...]) -> None:
    """Grão declarado em METRICAS: sem nulo e sem repetição, ANTES de gravar."""
    if not grao:
        raise ValueError(f"{nome}: tabela gravada sem grão declarado em METRICAS")
    cols = ", ".join(f'"{c}"' for c in grao)
    nulas = con.execute(f"SELECT count(*) FROM {nome} WHERE " + " OR ".join(f'"{c}" IS NULL' for c in grao)).fetchall()[0][0]
    repetidas = con.execute(f"SELECT count(*) FROM (SELECT {cols} FROM {nome} GROUP BY ALL HAVING count(*) > 1)").fetchall()[0][0]
    if nulas or repetidas:
        raise RuntimeError(f"grão {grao}: {nulas:,} linhas com nulo, {repetidas:,} chaves repetidas")


def gravar_duckdb(cfg: dict, con, tabela: str, nome: str) -> int:
    """Grava a tabela `nome` da conexão em lake/gold/<tabela>, em lotes. HUGEINT (soma de inteiros no DuckDB) vira
    BIGINT: o Delta não grava HUGEINT."""
    colunas = [f'"{c}"::BIGINT AS "{c}"' if tipo == "HUGEINT" else f'"{c}"'
               for c, tipo, *_ in con.execute(f"DESCRIBE {nome}").fetchall()]
    leitor = con.sql(f"SELECT {', '.join(colunas)} FROM {nome}").to_arrow_reader(int(cfg["silver"]["batch_rows"]))
    write_deltalake(str(caminho_tabela(cfg, "gold", tabela)), leitor, mode="overwrite", schema_mode="overwrite")
    return con.execute(f"SELECT count(*) FROM {nome}").fetchall()[0][0]


def _sql_metrica(nome: str) -> str:
    return (METRICS_SQL / f"{nome}.sql").read_text(encoding="utf-8")


def construir_metricas(cfg: dict, registros: list[dict]) -> bool:
    """Roda METRICAS em ordem. Para na primeira falha."""
    etapa = "metricas"
    con = preparar_conexao(cfg)
    try:
        for nome, tipo, grao in METRICAS:
            t0 = time.time()
            print(f"métrica {nome} ...", flush=True)
            try:
                sql = _sql_metrica(nome)
                if tipo == "view":
                    con.execute(f"CREATE OR REPLACE TEMP VIEW {nome} AS {sql}")
                elif tipo == "checagem":
                    problemas = [p for (p,) in con.execute(sql).fetchall()]
                    if problemas:
                        raise RuntimeError(f"{len(problemas)} problema(s): " + "; ".join(problemas[:10]))
                elif tipo == "por_periodo":
                    periodos = [p for (p,) in con.execute("SELECT period FROM dim_period ORDER BY position").fetchall()]
                    for i, p in enumerate(periodos):
                        con.execute("SET VARIABLE periodo = ?::VARCHAR", [p])
                        con.execute(f"CREATE OR REPLACE TEMP TABLE {nome} AS {sql}" if i == 0 else f"INSERT INTO {nome} {sql}")
                else:   # tabela, auxiliar
                    con.execute(f"CREATE OR REPLACE TEMP TABLE {nome} AS {sql}")
                if tipo in GRAVADAS:
                    conferir_grao(con, nome, grao)
                    linhas = gravar_duckdb(cfg, con, f"metrics/{nome}", nome)
                    registros.append({"tabela": f"metrics/{nome}", "etapa": etapa, "linhas": linhas,
                                      "segundos": time.time() - t0, "status": "sucesso"})
                for auxiliar in LIBERAR.get(nome, []):
                    con.execute(f"DROP TABLE IF EXISTS {auxiliar}")
            except Exception as e:
                registros.append({"tabela": f"metrics/{nome}", "etapa": etapa, "status": "erro",
                                  "segundos": time.time() - t0, "mensagem": f"{type(e).__name__}: {e}"})
                return False
    finally:
        con.close()
    return True


# ---------------------------------------------------------------- execução

def versao_fonte(cfg: dict) -> int:
    principal = cfg["gold"]["fonte_principal"]
    return DeltaTable(str(caminho_tabela(cfg, "silver", cfg["gold"]["fontes"][principal]))).version()


def registrar_controle(cfg: dict, registros: list[dict], processado_em: datetime, versao: int | None) -> None:
    esquema = esquema_controle(cfg["bronze"]["fuso"])
    linhas = [{**{c.name: r.get(c.name) for c in esquema}, "processado_em": processado_em, "versao_fonte": versao}
              for r in registros]
    write_deltalake(str(caminho_tabela(cfg, "gold", CONTROLE)), pa.Table.from_pylist(linhas, schema=esquema), mode="append")


def executar(cfg: dict, etapa: str = "tudo", agora: datetime | None = None) -> int:
    """Reconstrói a gold NESTE processo (testes e notebook usam isto). 0 = sucesso, 1 = qualquer erro."""
    fuso = ZoneInfo(cfg["bronze"]["fuso"])
    processado_em = (agora or datetime.now(fuso)).astimezone(fuso)
    faltando = [t for t in cfg["gold"]["fontes"].values() if not eh_delta(caminho_tabela(cfg, "silver", t))]
    if faltando:
        print(f"A silver não está pronta (faltam: {', '.join(faltando)}): rode `python -m src.silver.build` antes.")
        return 1
    etapas = ETAPAS if etapa == "tudo" else [etapa]
    versao = versao_fonte(cfg)
    registros: list[dict] = []
    ok = True
    # if "modelos" in etapas: ok = construir_modelos(cfg, registros)   # imports de scikit-learn & cia. lá dentro
    if ok and "metricas" in etapas:
        ok = construir_metricas(cfg, registros)
    registrar_controle(cfg, registros, processado_em, versao)

    print(f"\nResumo da gold ({processado_em:%Y-%m-%d %H:%M %Z}; fonte principal versão {versao})")
    for r in registros:
        linhas = f"{r['linhas']:,}" if r.get("linhas") is not None else "-"
        print(f"{r['tabela']:<40} {linhas:>10}  {r['status']}")
        if r.get("mensagem"):
            print(f"    -> {r['mensagem']}")
    ok = ok and bool(registros) and all(r["status"] == "sucesso" for r in registros)
    return 0 if ok else 1
