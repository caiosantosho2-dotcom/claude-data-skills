"""Limpeza declarativa com rejeitados, reconciliação e limite (modelo da skill /limpeza).

Copie para `scripts/limpar.py` (ou `src/limpeza.py`) do projeto. As regras ficam no config.yaml,
seção `limpeza` (ver `modelos/regras_config.yaml` da skill). Rodar no PowerShell, com o venv ativo:

    python scripts/limpar.py                       # todas as tabelas declaradas
    python scripts/limpar.py --tabela vendas       # só uma
    python scripts/limpar.py --config config.yaml

Ordem fixa em cada linha (o primeiro motivo que falhar é o que fica; uma linha = um motivo):
    1. tipagem: TRIM, vazio -> nulo, TRY_CAST para o tipo declarado (texto que não converte NUNCA vira nulo em silêncio)
    2. correções declaradas (contadas)
    3. colunas derivadas
    4. rejeições: invalid_number -> null_key -> regras específicas (na ordem do config) -> duplicate_key
    5. marcações (booleanas; condição nula fica nula, não vira false)

Saídas por tabela: <saida.pasta>/<tabela> e <saida.pasta>/_rejected/<tabela> (parquet ou delta),
e o bloco de números no relatório docs/limpeza_<base>.md.
Para o processo (código 1) se: rejeição acima do limite (a tabela limpa NÃO é gravada; os rejeitados sim,
para investigar) ou bruto != limpo + rejeitado.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import duckdb
import yaml

SNAKE = re.compile(r"^[a-z][a-z0-9_]*$")
TIPOS_FLOAT = {"FLOAT", "DOUBLE", "REAL", "FLOAT4", "FLOAT8"}
MOTIVOS_GLOBAIS = {
    "invalid_number": "texto preenchido não converte para o tipo declarado",
    "null_key": "chave ou coluna obrigatória nula",
    "duplicate_key": "chave repetida: todas as linhas da chave vão para rejeitados, nenhuma é escolhida",
}
INICIO, FIM = "<!-- numeros:inicio -->", "<!-- numeros:fim -->"


def q(nome: str) -> str:
    return '"' + nome.replace('"', '""') + '"'


def lit(texto: str) -> str:
    return "'" + str(texto).replace("'", "''") + "'"


# ------------------------------------------------------------------ conexão e origem

def conectar(cfg: dict) -> duckdb.DuckDBPyConnection:
    d = cfg.get("duckdb", {})
    con = duckdb.connect()
    con.execute(f"SET memory_limit = '{d.get('memory_limit', '1GB')}'")
    con.execute(f"SET threads = {int(d.get('threads', 2))}")
    con.execute("SET enable_progress_bar = false")
    # Parâmetros das regras, lidos no SQL com getvariable('nome'). Valor simples ou {valor: ..., tipo: DATE}.
    for nome, valor in (cfg["limpeza"].get("parametros") or {}).items():
        if isinstance(valor, dict):
            con.execute(f"SET VARIABLE {nome} = ?::{valor['tipo']}", [valor["valor"]])
        else:
            con.execute(f"SET VARIABLE {nome} = ?", [valor])
    return con


def registrar_origem(con, nome: str, origem: dict) -> None:
    """View `nome` com as colunas da origem como texto (a regra nasce do texto que chegou)."""
    caminho = str(origem["caminho"]).replace("\\", "/")
    formato = origem.get("formato", "csv")
    if formato == "csv":
        extra = "".join(f", {k} = {lit(v) if isinstance(v, str) else v}" for k, v in (origem.get("opcoes") or {}).items())
        con.execute(f"CREATE OR REPLACE VIEW {q(nome)} AS SELECT * FROM "
                    f"read_csv({lit(caminho)}, all_varchar = true, header = true{extra})")
        return
    if formato == "parquet":
        rel = f"read_parquet({lit(caminho)})"
    elif formato == "delta":
        from deltalake import DeltaTable  # pelo _delta_log, nunca pelos .parquet da pasta

        con.register(f"__ds_{nome}", DeltaTable(caminho).to_pyarrow_dataset())
        rel = q(f"__ds_{nome}")
    else:
        raise ValueError(f"formato de origem desconhecido: {formato}")
    cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM {rel}").fetchall()]
    con.execute(f"CREATE OR REPLACE VIEW {q(nome)} AS SELECT "
                + ", ".join(f"CAST({q(c)} AS VARCHAR) AS {q(c)}" for c in cols) + f" FROM {rel}")


# ------------------------------------------------------------------ validação da declaração

def validar_declaracao(item: dict) -> None:
    erros = []
    nomes = [c["nome"] for c in item["colunas"]] + [d["nome"] for d in item.get("derivadas", [])] \
        + [m["nome"] for m in item.get("marcacoes", [])]
    erros += [f"nome fora do snake_case: {n}" for n in nomes if not SNAKE.match(n)]
    erros += [f"código de regra fora do snake_case: {r['regra']}"
              for r in item.get("rejeicoes", []) + item.get("correcoes", []) if not SNAKE.match(r["regra"])]
    erros += [f"regra sem motivo: {r['regra']}" for r in item.get("rejeicoes", []) + item.get("correcoes", [])
              if not r.get("motivo")]
    for c in item["colunas"]:
        base = c["tipo"].upper().split("(")[0].strip()
        if base in TIPOS_FLOAT and not c.get("permitir_float"):
            erros.append(f"{c['nome']}: {c['tipo']} proibido (dinheiro em DECIMAL(18,4); "
                         "se for medida física mesmo, declare permitir_float: true)")
    if len(set(nomes)) != len(nomes):
        erros.append("nomes de coluna repetidos")
    if erros:
        raise ValueError(f"declaração de {item['tabela']} inválida: " + "; ".join(erros))


# ------------------------------------------------------------------ SQL da limpeza

def sql_base(item: dict, origem: str) -> str:
    """Uma consulta com: originais (__o_*), tipadas, corrigidas, derivadas, flags (__c_, __v_, __m_), _regra e _motivo."""
    colunas, rastreio = item["colunas"], item.get("rastreio", [])
    originais = [f"{q(c['origem'])} AS {q('__o_' + c['origem'])}" for c in colunas]
    tipadas, invalidas, vazias = [], [], []
    for c in colunas:
        texto = f"NULLIF(TRIM({q(c['origem'])}), '')"
        vazias.append(f"({q(c['origem'])} IS NOT NULL AND TRIM({q(c['origem'])}) = '') AS {q('__v_' + c['nome'])}")
        if c["tipo"].upper() == "VARCHAR":
            tipadas.append(f"{texto} AS {q(c['nome'])}")
        else:
            tipadas.append(f"TRY_CAST({texto} AS {c['tipo']}) AS {q(c['nome'])}")
            invalidas.append(f"CASE WHEN {texto} IS NOT NULL AND TRY_CAST({texto} AS {c['tipo']}) IS NULL "
                             f"THEN {lit(c['origem'])} END")
    inv = f"concat_ws(', ', {', '.join(invalidas)})" if invalidas else "''"
    ctes = [f"t AS (SELECT {', '.join(originais + tipadas + vazias + [q(r) for r in rastreio])}, "
            f"NULLIF({inv}, '') AS __invalidas FROM {q(origem)})"]

    anterior = "t"
    for i, c in enumerate(item.get("correcoes", [])):  # uma CTE por correção, em ordem
        cond = f"COALESCE(({c['condicao']}), false)"
        ctes.append(f"c{i} AS (SELECT * REPLACE (CASE WHEN {cond} THEN ({c['valor']}) ELSE {q(c['coluna'])} END "
                    f"AS {q(c['coluna'])}), {cond} AS {q('__c_' + c['regra'])} FROM {anterior})")
        anterior = f"c{i}"

    extras = [f"({d['expressao']}) AS {q(d['nome'])}" for d in item.get("derivadas", [])]
    chave = item.get("chave", [])
    if chave:
        extras.append(f"count(*) OVER (PARTITION BY {', '.join(q(k) for k in chave)}) AS __n_chave")
    ctes.append(f"d AS (SELECT *{''.join(', ' + x for x in extras)} FROM {anterior})")

    casos = [("invalid_number", "__invalidas IS NOT NULL",
              f"{lit(MOTIVOS_GLOBAIS['invalid_number'] + ': ')} || __invalidas")]
    obrig = list(dict.fromkeys(item.get("obrigatorias", []) + chave))
    if obrig:
        casos.append(("null_key", " OR ".join(f"{q(k)} IS NULL" for k in obrig), lit(MOTIVOS_GLOBAIS["null_key"])))
    casos += [(r["regra"], f"COALESCE(({r['condicao']}), false)", lit(r["motivo"])) for r in item.get("rejeicoes", [])]
    if chave:
        casos.append(("duplicate_key", "__n_chave > 1", lit(MOTIVOS_GLOBAIS["duplicate_key"])))
    regra = "CASE " + " ".join(f"WHEN {c} THEN {lit(r)}" for r, c, _ in casos) + " END"
    motivo = "CASE " + " ".join(f"WHEN {c} THEN {m}" for _, c, m in casos) + " END"
    marcas = [f"({m['condicao']}) AS {q('__m_' + m['nome'])}" for m in item.get("marcacoes", [])]

    return f"WITH {', '.join(ctes)} SELECT *, {regra} AS _regra, {motivo} AS _motivo" \
           f"{''.join(', ' + x for x in marcas)} FROM d"


def sql_saidas(item: dict, base: str) -> tuple[str, str]:
    rastreio = [q(r) for r in item.get("rastreio", [])]
    finais = [q(c["nome"]) for c in item["colunas"] if not c.get("descartar")]
    finais += [q(d["nome"]) for d in item.get("derivadas", [])]
    finais += [f"{q('__m_' + m['nome'])} AS {q(m['nome'])}" for m in item.get("marcacoes", [])]
    limpo = f"SELECT {', '.join(finais + rastreio)}, getvariable('processado_em') AS _processado_em " \
            f"FROM ({base}) WHERE _regra IS NULL"
    originais = [f"{q('__o_' + c['origem'])} AS {q(c['origem'])}" for c in item["colunas"]]
    rejeitado = f"SELECT {', '.join(originais + rastreio)}, _regra, _motivo, " \
                f"getvariable('processado_em') AS _processado_em FROM ({base}) WHERE _regra IS NOT NULL"
    return limpo, rejeitado


# ------------------------------------------------------------------ gravação e contagem

def gravar(con, sql: str, destino: Path, formato: str, lote: int) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    if formato == "parquet":
        arquivo = destino.with_suffix(".parquet")
        tmp = arquivo.with_suffix(".tmp.parquet")
        con.execute(f"COPY ({sql}) TO {lit(str(tmp).replace(chr(92), '/'))} (FORMAT parquet)")
        os.replace(tmp, arquivo)  # troca de uma vez: idempotente, sem arquivo pela metade
    elif formato == "delta":
        from deltalake import write_deltalake

        rel = con.sql(sql)
        leitor = rel.to_arrow_reader(lote) if hasattr(rel, "to_arrow_reader") else rel.fetch_record_batch(lote)
        write_deltalake(str(destino), leitor, mode="overwrite", schema_mode="overwrite")
    else:
        raise ValueError(f"formato de saída desconhecido: {formato}")


def contar_saida(con, destino: Path, formato: str) -> int:
    if formato == "parquet":
        caminho = str(destino.with_suffix(".parquet")).replace("\\", "/")
        return con.execute(f"SELECT count(*) FROM read_parquet({lit(caminho)})").fetchall()[0][0]
    from deltalake import DeltaTable

    return DeltaTable(str(destino)).to_pyarrow_dataset().count_rows()


# ------------------------------------------------------------------ uma tabela

def limpar_tabela(con, cfg: dict, item: dict) -> dict:
    lcfg = cfg["limpeza"]
    tabela = item["tabela"]
    validar_declaracao(item)
    origem = f"origem_{tabela}"
    registrar_origem(con, origem, item["origem"])
    base = sql_base(item, origem)

    # Passo único de contagem: por regra, correções, vazios e marcações.
    correcoes = [c["regra"] for c in item.get("correcoes", [])]
    marcas = [m["nome"] for m in item.get("marcacoes", [])]
    vazias = [c["nome"] for c in item["colunas"]]
    aggs = ["count(*) AS n"]
    aggs += [f"count(*) FILTER (WHERE {q('__c_' + c)}) AS {q('c:' + c)}" for c in correcoes]
    aggs += [f"count(*) FILTER (WHERE {q('__v_' + v)}) AS {q('v:' + v)}" for v in vazias]
    aggs += [f"count(*) FILTER (WHERE {q('__m_' + m)}) AS {q('m:' + m)}" for m in marcas]
    aggs += [f"count(*) FILTER (WHERE {q('__m_' + m)} IS NULL) AS {q('mn:' + m)}" for m in marcas]
    cur = con.execute(f"SELECT _regra, {', '.join(aggs)} FROM ({base}) GROUP BY _regra")
    nomes = [d[0] for d in cur.description]
    grupos = [dict(zip(nomes, r)) for r in cur.fetchall()]

    bruto = sum(g["n"] for g in grupos)
    aceitos = next((g for g in grupos if g["_regra"] is None), {k: 0 for k in nomes})
    por_regra = {g["_regra"]: g["n"] for g in grupos if g["_regra"] is not None}
    n_rej = sum(por_regra.values())
    pct = n_rej / bruto if bruto else 0.0
    limite = float(item.get("limite_rejeicao", lcfg.get("limite_rejeicao", 0.01)))

    r = {"tabela": tabela, "bruto": bruto, "rejeitado": n_rej, "pct": pct, "limite": limite,
         "por_regra": por_regra, "item": item,
         "correcoes": {c: aceitos.get("c:" + c, 0) for c in correcoes},
         "correcoes_total": {c: sum(g.get("c:" + c, 0) for g in grupos) for c in correcoes},
         "vazios": {v: aceitos.get("v:" + v, 0) for v in vazias},
         "marcas": {m: (aceitos.get("m:" + m, 0), aceitos.get("mn:" + m, 0)) for m in marcas},
         "limpo": None, "status": "erro", "mensagem": ""}

    saida = lcfg["saida"]
    pasta, formato, lote = Path(saida["pasta"]), saida.get("formato", "parquet"), int(saida.get("lote", 100_000))
    sql_limpo, sql_rej = sql_saidas(item, base)
    gravar(con, sql_rej, pasta / "_rejected" / tabela, formato, lote)  # sempre: é o que se investiga
    if pct > limite:
        r["mensagem"] = f"rejeição {pct:.2%} acima do limite de {limite:.2%}; tabela limpa NÃO gravada"
        return r
    gravar(con, sql_limpo, pasta / tabela, formato, lote)

    # Reconciliação pelos arquivos gravados: bruto = limpo + rejeitado.
    r["limpo"] = contar_saida(con, pasta / tabela, formato)
    rej_gravado = contar_saida(con, pasta / "_rejected" / tabela, formato)
    if bruto != r["limpo"] + rej_gravado:
        r["mensagem"] = f"bruto ({bruto:,}) != limpo ({r['limpo']:,}) + rejeitado ({rej_gravado:,})"
        return r
    r["status"], r["mensagem"] = "sucesso", "bruto = limpo + rejeitado"
    return r


# ------------------------------------------------------------------ relatório

def pct_br(x: float) -> str:
    return f"{x:.2%}".replace(".", ",")


def n_br(x) -> str:
    return "–" if x is None else f"{x:,}".replace(",", ".")


def bloco_numeros(resultados: list[dict], processado_em: str) -> str:
    L = [INICIO, f"_Gerado por `limpar.py` em {processado_em}. Não editar à mão: rode de novo._", "",
         "### Reconciliação", "| tabela | bruto | limpo | rejeitado | % rejeitado | limite | bruto = limpo + rejeitado | status |",
         "|---|---:|---:|---:|---:|---:|---|---|"]
    for r in resultados:
        fecha = "–" if r["limpo"] is None else ("✅" if r["bruto"] == r["limpo"] + r["rejeitado"] else "❌")
        L.append(f"| {r['tabela']} | {n_br(r['bruto'])} | {n_br(r['limpo'])} | {n_br(r['rejeitado'])} | "
                 f"{pct_br(r['pct'])} | {pct_br(r['limite'])} | {fecha} | {r['status']}: {r['mensagem']} |")
    L += ["", "### Regras aplicadas", "| tabela | regra | ação | linhas afetadas | % | motivo |", "|---|---|---|---:|---:|---|"]
    for r in resultados:
        it, b = r["item"], r["bruto"] or 1
        globais = ["invalid_number", "null_key"] + [x["regra"] for x in it.get("rejeicoes", [])] \
            + (["duplicate_key"] if it.get("chave") else [])
        motivos = {x["regra"]: x["motivo"] for x in it.get("rejeicoes", [])} | MOTIVOS_GLOBAIS
        for g in globais:
            n = r["por_regra"].get(g, 0)
            L.append(f"| {r['tabela']} | `{g}` | rejeitar | {n_br(n)} | {pct_br(n / b)} | {motivos[g]} |")
        for c in it.get("correcoes", []):
            n = r["correcoes"][c["regra"]]
            L.append(f"| {r['tabela']} | `{c['regra']}` (`{c['coluna']}`) | corrigir | {n_br(n)} | {pct_br(n / b)} | "
                     f"{c['motivo']} (no bruto: {n_br(r['correcoes_total'][c['regra']])}) |")
        for v, n in r["vazios"].items():
            if n:
                L.append(f"| {r['tabela']} | `vazio_para_nulo` (`{v}`) | corrigir | {n_br(n)} | {pct_br(n / b)} | "
                         "texto vazio ou só espaços vira nulo (regra global) |")
        for m in it.get("marcacoes", []):
            sim, nulo = r["marcas"][m["nome"]]
            L.append(f"| {r['tabela']} | `{m['nome']}` | manter e sinalizar | {n_br(sim)} | {pct_br(sim / b)} | "
                     f"{m.get('motivo', '')}{f' ({n_br(nulo)} nulas)' if nulo else ''} |")
    L += ["", FIM]
    return "\n".join(L)


def escrever_relatorio(caminho: Path, base: str, bloco: str) -> None:
    if caminho.exists():
        texto = caminho.read_text(encoding="utf-8")
        if INICIO in texto and FIM in texto:
            antes, resto = texto.split(INICIO, 1)
            texto = antes + bloco + resto.split(FIM, 1)[1]
        else:
            texto = texto.rstrip() + "\n\n## Números da última execução\n" + bloco + "\n"
    else:
        texto = (f"# Limpeza — {base}\n\n> Regras aprovadas a partir de `docs/perfil_{base}.md`. "
                 "O porquê de cada regra está no documento de decisões do projeto.\n\n"
                 f"## Números da última execução\n{bloco}\n\n## E daí?\n<conclusão, impacto nos totais, limitações>\n")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto, encoding="utf-8")


# ------------------------------------------------------------------ main

def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Limpeza declarativa (regras na seção `limpeza` do config).")
    p.add_argument("--config", default="config.yaml")
    p.add_argument("--tabela", default="", help="só esta tabela")
    a = p.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    with open(a.config, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    lcfg = cfg["limpeza"]
    processado_em = datetime.now().astimezone()
    con = conectar(cfg)
    con.execute("SET VARIABLE processado_em = ?::TIMESTAMPTZ", [processado_em.isoformat()])

    itens = [i for i in lcfg["tabelas"] if not a.tabela or i["tabela"] == a.tabela]
    if not itens:
        print(f"tabela não declarada: {a.tabela}")
        return 1
    resultados = []
    for item in itens:  # uma tabela por vez (memória)
        try:
            r = limpar_tabela(con, cfg, item)
        except Exception as e:  # erro numa tabela não esconde as outras; o código de saída mostra
            r = {"tabela": item["tabela"], "bruto": 0, "limpo": None, "rejeitado": 0, "pct": 0.0,
                 "limite": float(lcfg.get("limite_rejeicao", 0.01)), "por_regra": {}, "item": item,
                 "correcoes": {c["regra"]: 0 for c in item.get("correcoes", [])},
                 "correcoes_total": {c["regra"]: 0 for c in item.get("correcoes", [])},
                 "vazios": {}, "marcas": {m["nome"]: (0, 0) for m in item.get("marcacoes", [])},
                 "status": "erro", "mensagem": f"{type(e).__name__}: {e}"}
        resultados.append(r)
        print(f"{r['tabela']:<30} bruto {n_br(r['bruto']):>12} limpo {n_br(r['limpo']):>12} "
              f"rejeitado {n_br(r['rejeitado']):>10} ({pct_br(r['pct'])}) {r['status']}: {r['mensagem']}")

    base = lcfg.get("base", "base")
    relatorio = Path(lcfg.get("relatorio", f"docs/limpeza_{base}.md"))
    escrever_relatorio(relatorio, base, bloco_numeros(resultados, processado_em.strftime("%Y-%m-%d %H:%M:%S %z")))
    print(f"relatório: {relatorio}")
    return 0 if all(r["status"] == "sucesso" for r in resultados) else 1


if __name__ == "__main__":
    raise SystemExit(main())
