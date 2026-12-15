"""Silver: reconstrói clean e context a partir da carga mais recente da bronze.

Modelo da skill /lakehouse. Origem: C:\\Dashboard_Lakehouse\\src\\silver\\build.py (commit 6a3b3c8), decisões S2, S3,
S8, S10-S16, S20, P2, P6, P8. Copiar para src/silver/build.py.
O que adaptar: em geral, nada no código. Tudo vem do config:
- `silver.variaveis`: parâmetros das regras e dos SQL, como variáveis do DuckDB (`getvariable('nome')`);
- `silver.clean`: uma entrada por arquivo da bronze (colunas e tipos, obrigatórias, chave, rejeições em ordem,
  derivadas, marcações);
- `silver.context`: uma entrada por tabela do star schema (SQL em sql/silver/, chave, pré-condições, contagens de
  órfãos, `grao_de` para o fato).
As regras específicas só entram DEPOIS do perfil da bronze (/perfil) e seguem a /limpeza.

Uso: python -m src.silver.build [--config config.yaml]

- clean: uma tabela por arquivo, tipada, snake_case, regras globais + específicas declaradas no config. O que falhar
  vai para silver/_rejected/<tabela> com o motivo (UM motivo por linha: o da primeira regra que falhar).
- context: star schema a partir das consultas em sql/silver/, com o membro desconhecido -1 nas dimensões.
- Falha na clean (inclui rejeição acima do limite) = a context não é montada. Na context, para na 1ª tabela com erro.
  A versão anterior de cada tabela continua no lake até uma execução com sucesso (S13).
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import pyarrow as pa
from deltalake import DeltaTable, write_deltalake

from src.comum import RAIZ, caminho_tabela, carregar_config, conectar_duckdb, eh_delta, ler_delta, registrar_delta

CONTROLE = "_controle_silver"
REJEITADOS = "_rejected"


def q(nome: str) -> str:
    """Identificador SQL entre aspas."""
    return '"' + nome.replace('"', '""') + '"'


def esquema_controle(fuso: str) -> pa.Schema:
    return pa.schema([
        ("tabela", pa.string()),
        ("camada", pa.string()),
        ("data_carga_bronze", pa.string()),
        ("processado_em", pa.timestamp("us", tz=fuso)),
        ("linhas_entrada", pa.int64()),
        ("linhas_saida", pa.int64()),
        ("linhas_rejeitadas", pa.int64()),
        ("pct_rejeitado", pa.float64()),
        ("status", pa.string()),
        ("mensagem", pa.string()),
    ])


def preparar_conexao(cfg: dict, processado_em: datetime) -> duckdb.DuckDBPyConnection:
    """Conexão com os limites do config e os parâmetros da silver como variáveis SQL (S14).

    config: silver.variaveis: [{nome: day_min, valor: 1, tipo: INTEGER}, {nome: lista_x, valor: [a, b], tipo: VARCHAR[]}]
    Nenhum número de regra fica escrito no SQL: ele lê getvariable('nome').
    """
    con = conectar_duckdb(cfg)
    con.execute(f"SET TimeZone = '{cfg['bronze']['fuso']}'")
    for v in cfg["silver"].get("variaveis", []):
        con.execute(f"SET VARIABLE {v['nome']} = ?::{v['tipo']}", [v["valor"]])
    con.execute("SET VARIABLE processado_em = ?::TIMESTAMPTZ", [processado_em.isoformat()])
    return con


def contar(con: duckdb.DuckDBPyConnection, sql: str) -> int:
    # DuckDB 2.0: relação não tem fetchone(); use fetchall()[0][0].
    return con.sql(sql).fetchall()[0][0]


def carga_mais_recente(cfg: dict, tabela_bronze: str) -> str:
    caminho = caminho_tabela(cfg, "bronze", tabela_bronze)
    if not eh_delta(caminho):
        raise FileNotFoundError(f"bronze/{tabela_bronze} não existe: rode a ingestão da bronze primeiro")
    datas = {p["_data_carga"] for p in DeltaTable(str(caminho)).partitions()}
    if not datas:
        raise ValueError(f"bronze/{tabela_bronze} não tem nenhuma carga")
    return max(datas)


def gravar(con: duckdb.DuckDBPyConnection, cfg: dict, sql: str, destino: Path) -> None:
    """Grava o resultado da consulta em Delta, em lotes, substituindo a tabela (versão nova, histórico mantido).
    schema_mode="overwrite": uma coluna nova no config gera versão nova em vez de erro (S16)."""
    leitor = con.sql(sql).to_arrow_reader(int(cfg["silver"]["batch_rows"]))
    write_deltalake(str(destino), leitor, mode="overwrite", schema_mode="overwrite")


# ---------------------------------------------------------------- clean

def sql_clean(item: dict, origem: str) -> str:
    """Consulta com as colunas originais (__o_*), as tipadas, as derivadas e a rejeição (_regra + _motivo).

    _regra é o código (snake_case) e _motivo a frase de negócio, no mesmo formato da skill /limpeza.
    Vale a primeira regra que falhar, nesta ordem: invalid_number, null_key, rejeições do config (em ordem),
    duplicate_key. Nulo = linha aceita. Condição que dá NULL não rejeita (S11): só rejeita o que comprovadamente falha.
    """
    colunas = item["colunas"]
    originais = [f"{q(c['origem'])} AS {q('__o_' + c['origem'])}" for c in colunas]
    tipadas = []
    invalidas = []
    for c in colunas:
        texto = f"NULLIF(TRIM({q(c['origem'])}), '')"
        if c["tipo"].upper() == "VARCHAR":
            tipadas.append(f"{texto} AS {q(c['nome'])}")
        else:
            tipadas.append(f"TRY_CAST({texto} AS {c['tipo']}) AS {q(c['nome'])}")
            # Texto preenchido que não converteu: nunca vira nulo em silêncio.
            invalidas.append(f"(NULLIF(TRIM({q('__o_' + c['origem'])}), '') IS NOT NULL AND {q(c['nome'])} IS NULL)")
    derivadas = [f"{d['expressao']} AS {q(d['nome'])}" for d in item.get("derivadas", [])]
    chave = item.get("chave", [])
    if chave:
        derivadas.append(f"count(*) OVER (PARTITION BY {', '.join(q(k) for k in chave)}) AS __n_chave")

    casos = []
    if invalidas:
        casos.append(("invalid_number", "texto preenchido que não converte para o tipo", " OR ".join(invalidas)))
    obrigatorias = list(dict.fromkeys(item.get("obrigatorias", []) + chave))
    if obrigatorias:
        casos.append(("null_key", "chave ou coluna obrigatória nula",
                      " OR ".join(f"{q(k)} IS NULL" for k in obrigatorias)))
    casos += [(r["regra"], r["motivo"], r["condicao"]) for r in item.get("rejeicoes", [])]
    if chave:
        # S10: TODAS as linhas da chave repetida vão para _rejected; nenhuma é escolhida no lugar das outras.
        casos.append(("duplicate_key", "chave repetida: todas as linhas dela rejeitadas", "__n_chave > 1"))

    def caso(i: int) -> str:
        """CASE que devolve o campo i (0 = regra, 1 = motivo) da primeira condição verdadeira; aspas escapadas."""
        if not casos:
            return "NULL::VARCHAR"
        return "CASE " + " ".join(
            f"WHEN COALESCE(({c[2]}), false) THEN '{c[i].replace(chr(39), chr(39) * 2)}'" for c in casos) + " END"

    return f"""
        WITH t AS (SELECT {', '.join(originais + tipadas)}, _data_carga FROM {origem}),
             d AS (SELECT *{''.join(', ' + x for x in derivadas)} FROM t)
        SELECT *, {caso(0)} AS _regra, {caso(1)} AS _motivo FROM d
    """


def construir_clean(con: duckdb.DuckDBPyConnection, cfg: dict, item: dict) -> dict:
    tabela = item["tabela"]
    registro = {"tabela": f"clean/{tabela}", "camada": "clean", "status": "erro"}
    carga = carga_mais_recente(cfg, item["origem"])
    registro["data_carga_bronze"] = carga

    origem = f"bronze_{tabela}"
    registrar_delta(con, origem, caminho_tabela(cfg, "bronze", item["origem"]), carga=carga)
    base = sql_clean(item, origem)

    finais = [q(c["nome"]) for c in item["colunas"] if not c.get("descartar")]
    finais += [q(d["nome"]) for d in item.get("derivadas", [])]
    # Marcação: linha estranha mas legítima fica, com uma coluna booleana (nula se a condição der nulo, S11).
    finais += [f"({m['condicao']}) AS {q(m['nome'])}" for m in item.get("marcacoes", [])]
    sql_aceitas = f"""SELECT {', '.join(finais)}, _data_carga, getvariable('processado_em') AS _processado_em
                      FROM ({base}) WHERE _regra IS NULL"""
    # Rejeitadas guardam o TEXTO ORIGINAL da bronze + _regra + _motivo: dá para investigar sem voltar ao CSV.
    originais = [f"{q('__o_' + c['origem'])} AS {q(c['origem'])}" for c in item["colunas"]]
    sql_rejeitadas = f"""SELECT {', '.join(originais)}, _regra, _motivo, _data_carga,
                                getvariable('processado_em') AS _processado_em
                         FROM ({base}) WHERE _regra IS NOT NULL"""

    destino = caminho_tabela(cfg, "silver", f"clean/{tabela}")
    destino_rej = caminho_tabela(cfg, "silver", f"{REJEITADOS}/{tabela}")
    gravar(con, cfg, sql_aceitas, destino)
    gravar(con, cfg, sql_rejeitadas, destino_rej)

    # Conferência: bronze = clean + rejeitadas, contando pelas tabelas Delta gravadas (F3).
    entrada = contar(con, f"SELECT count(*) FROM {origem}")
    saida = ler_delta(con, destino).aggregate("count(*)").fetchall()[0][0]
    rejeitadas = ler_delta(con, destino_rej)
    n_rej = rejeitadas.aggregate("count(*)").fetchall()[0][0]
    por_motivo = rejeitadas.aggregate("_regra, count(*) AS n").order("n DESC").fetchall()
    pct = n_rej / entrada if entrada else 0.0
    registro.update(linhas_entrada=entrada, linhas_saida=saida, linhas_rejeitadas=n_rej, pct_rejeitado=pct)

    detalhe = ", ".join(f"{m}={n:,}" for m, n in por_motivo) or "nenhuma rejeitada"
    limite = float(cfg["silver"]["limite_rejeicao"])
    if entrada != saida + n_rej:
        registro["mensagem"] = f"bronze ({entrada:,}) != clean ({saida:,}) + rejeitadas ({n_rej:,})"
    elif pct > limite:
        # O que foi rejeitado fica gravado em _rejected para investigar; a context não roda.
        registro["mensagem"] = f"rejeição {pct:.2%} acima do limite de {limite:.0%} ({detalhe})"
    else:
        registro["status"] = "sucesso"
        registro["mensagem"] = detalhe
    return registro


# ---------------------------------------------------------------- context

def nome_curto(tabela: str) -> str:
    return tabela.rsplit("/", 1)[-1]


def construir_context(con: duckdb.DuckDBPyConnection, cfg: dict, item: dict, carga: str) -> dict:
    tabela = item["tabela"]
    registro = {"tabela": f"context/{tabela}", "camada": "context", "data_carga_bronze": carga,
                "linhas_rejeitadas": 0, "pct_rejeitado": 0.0, "status": "erro"}
    sql = (RAIZ / item["sql"]).read_text(encoding="utf-8")

    # Pré-condições: cada consulta tem que devolver 0 (ex.: "um dia com duas semanas"); senão, erro e nada gravado.
    for pre in item.get("pre_condicoes", []):
        n = contar(con, pre["sql"])
        if n:
            registro["mensagem"] = f"pré-condição falhou: {pre['nome']} ({n:,}); tabela não gravada"
            return registro

    chave = item.get("chave", [])
    if chave:
        # Chave não nula e única (regra global das dimensões), conferida ANTES de gravar.
        ks = ", ".join(q(k) for k in chave)
        nulas = contar(con, f"SELECT count(*) FROM ({sql}) WHERE " + " OR ".join(f"{q(k)} IS NULL" for k in chave))
        repetidas = contar(con, f"SELECT count(*) FROM (SELECT {ks} FROM ({sql}) GROUP BY ALL HAVING count(*) > 1)")
        if nulas or repetidas:
            registro["mensagem"] = f"chave {chave}: {nulas:,} nulas, {repetidas:,} repetidas; tabela não gravada"
            return registro

    # Contagens (ex.: órfãos que caíram no -1) ANTES de gravar, sobre a consulta como view com o nome da tabela.
    # Órfãos acima do limite_rejeicao = erro e nada gravado (S20): o -1 absorve pouco, nunca muito.
    nome = nome_curto(tabela)
    con.execute(f"CREATE OR REPLACE TEMP VIEW {nome} AS {sql}")
    try:
        contagens = [(c, contar(con, c["sql"])) for c in item.get("contagens", [])]
        total = contar(con, f"SELECT count(*) FROM {nome}") if any(c.get("orfaos") for c, _ in contagens) else 0
    finally:
        con.execute(f"DROP VIEW IF EXISTS {nome}")
    mensagens = [f"{c['nome']}={n:,}" for c, n in contagens]
    limite = float(cfg["silver"]["limite_rejeicao"])
    acima = [f"{c['nome']} {n / total:.2%}" for c, n in contagens if c.get("orfaos") and total and n / total > limite]
    if acima:
        registro["mensagem"] = (f"órfãos acima do limite de {limite:.0%}: {', '.join(acima)}; tabela não gravada; "
                                + ", ".join(mensagens))
        return registro

    destino = caminho_tabela(cfg, "silver", f"context/{tabela}")
    gravar(con, cfg, sql, destino)
    registrar_delta(con, nome, destino)  # as próximas consultas leem o que foi gravado, não a consulta em memória
    saida = contar(con, f"SELECT count(*) FROM {nome}")
    registro["linhas_saida"] = saida

    if item.get("grao_de"):
        # Fato com o grão da clean de origem: nenhuma linha pode sumir nem duplicar nas junções.
        entrada = contar(con, f"SELECT count(*) FROM clean_{item['grao_de']}")
        registro["linhas_entrada"] = entrada
        if entrada != saida:
            registro["mensagem"] = f"clean_{item['grao_de']} ({entrada:,}) != {nome} ({saida:,}); " + ", ".join(mensagens)
            return registro
    registro["status"] = "sucesso"
    registro["mensagem"] = ", ".join(mensagens) or None
    return registro


# ---------------------------------------------------------------- execução

def registrar_controle(cfg: dict, registro: dict, processado_em: datetime) -> None:
    linha = {campo.name: registro.get(campo.name) for campo in esquema_controle(cfg["bronze"]["fuso"])}
    linha["processado_em"] = processado_em
    tabela = pa.Table.from_pylist([linha], schema=esquema_controle(cfg["bronze"]["fuso"]))
    write_deltalake(str(caminho_tabela(cfg, "silver", CONTROLE)), tabela, mode="append")


def _tentar(funcao, registro_base: dict, *args) -> dict:
    """Roda uma etapa; exceção vira registro de erro com a mensagem (o processo segue para o controle)."""
    try:
        return funcao(*args)
    except Exception as e:
        return {**registro_base, "status": "erro", "mensagem": f"{type(e).__name__}: {e}"}


def executar(cfg: dict, agora: datetime | None = None) -> int:
    """Reconstrói a silver. Devolve 0 se tudo deu certo, 1 em qualquer erro."""
    fuso = ZoneInfo(cfg["bronze"]["fuso"])
    processado_em = (agora or datetime.now(fuso)).astimezone(fuso)
    con = preparar_conexao(cfg, processado_em)
    registros = []

    for item in cfg["silver"]["clean"]:
        print(f"clean/{item['tabela']} ...", flush=True)
        reg = _tentar(construir_clean, {"tabela": f"clean/{item['tabela']}", "camada": "clean"}, con, cfg, item)
        registrar_controle(cfg, reg, processado_em)
        registros.append(reg)

    if all(r["status"] == "sucesso" for r in registros):
        # Cada SQL da context enxerga a clean como clean_<tabela> e as já montadas pelo nome curto (ex.: dim_product).
        for item in cfg["silver"]["clean"]:
            registrar_delta(con, f"clean_{item['tabela']}", caminho_tabela(cfg, "silver", f"clean/{item['tabela']}"))
        carga = ", ".join(sorted({r["data_carga_bronze"] for r in registros}))
        for item in cfg["silver"]["context"]:
            print(f"context/{item['tabela']} ...", flush=True)
            base = {"tabela": f"context/{item['tabela']}", "camada": "context", "data_carga_bronze": carga}
            reg = _tentar(construir_context, base, con, cfg, item, carga)
            registrar_controle(cfg, reg, processado_em)
            registros.append(reg)
            if reg["status"] != "sucesso":
                break  # as próximas tabelas dependem desta
    else:
        print("\nA clean teve erro: a context NÃO foi montada.")
    con.close()

    print(f"\nResumo da silver ({processado_em:%Y-%m-%d %H:%M %Z})")
    print(f"{'tabela':<36} {'entrada':>11} {'saída':>11} {'rejeit.':>8} {'%':>6}  status")
    for r in registros:
        def fmt(v):
            return f"{v:,}" if isinstance(v, int) else "-"
        pct = f"{r['pct_rejeitado']:.2%}" if r.get("pct_rejeitado") is not None else "-"
        print(f"{r['tabela']:<36} {fmt(r.get('linhas_entrada')):>11} {fmt(r.get('linhas_saida')):>11} "
              f"{fmt(r.get('linhas_rejeitadas')):>8} {pct:>6}  {r['status']}")
        if r.get("mensagem"):
            print(f"    -> {r['mensagem']}")
    esperadas = len(cfg["silver"]["clean"]) + len(cfg["silver"]["context"])
    ok = len(registros) == esperadas and all(r["status"] == "sucesso" for r in registros)
    print(f"\n{sum(r['status'] == 'sucesso' for r in registros)} de {esperadas} tabelas com sucesso.")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reconstrói a silver (clean + context) a partir da bronze.")
    parser.add_argument("--config", help="caminho do config.yaml (padrão: config.yaml da raiz)")
    args = parser.parse_args(argv)
    return executar(carregar_config(args.config))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
