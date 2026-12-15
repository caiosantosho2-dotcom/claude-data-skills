"""Exportação: `python -m src.gold.export` (gold -> JSONs do consumidor, validados por contrato).

Modelo da skill /metricas. Origem: C:\\Dashboard_Lakehouse\\src\\gold\\export.py (commit 6a3b3c8), decisões G8, G31,
G34, G36-G39. Copiar para src/gold/export.py.
O que adaptar:
- ARQUIVOS: um item por JSON (nome base, grão em texto, por período ou não, chave do grão, nº de linhas se fixo,
  contrato). O SQL de cada um fica em sql/gold/export/<base>.sql;
- montar_manifest: as seções que o consumidor lê (períodos, parâmetros);
- formato: aqui {"grao", "linhas": [objetos]}. Se os arquivos ficarem grandes, o projeto de origem usa um formato
  compacto (dimensões viram índices) com ida e volta testada.
Do config: paths.export, paths.contratos, gold.exportacao.versao_contrato e limite_bytes.

Nenhuma métrica é calculada aqui: o SQL de cada arquivo só renomeia para o contrato, arredonda e ordena.
Tudo é gravado numa pasta TEMPORÁRIA e validado (contrato de cada arquivo, grão sem repetição, nº de linhas, bytes,
manifest com sha256). A pasta de saída só é trocada se tudo passar; se algo falhar, código 1 e a pasta anterior fica.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from deltalake import DeltaTable

from src.comum import RAIZ, caminho_tabela, carregar_config, conectar_duckdb, eh_delta, registrar_delta
from src.gold import build

EXPORT_SQL = RAIZ / "sql" / "gold" / "export"


@dataclass(frozen=True)
class Arquivo:
    """Um JSON do contrato."""
    base: str                      # nome do SQL e do arquivo (kpis -> kpis.json ou kpis_<periodo>.json)
    grao: str                      # o que é uma linha, em texto (vai no próprio JSON)
    contrato: str                  # contracts/<contrato>.schema.json
    por_periodo: bool = False
    chave: tuple[str, ...] = ()    # grão: nenhuma linha pode repetir a combinação
    linhas: int | None = None      # nº de linhas esperado, se fixo


# Na ordem do manifest.
ARQUIVOS = [
    Arquivo("kpis", "1 linha por categoria (ou 'todos')", "kpis", por_periodo=True, chave=("categoria",)),
]


def periodos(cfg: dict) -> list[str]:
    return [p["periodo"] for p in cfg["gold"]["metricas"]["periodos"]]


def nomes_arquivos(cfg: dict) -> list[tuple[Arquivo, str, str | None]]:
    """(arquivo, nome do JSON, período) de todos os arquivos, na ordem do manifest."""
    saida = []
    for a in ARQUIVOS:
        for p in (periodos(cfg) if a.por_periodo else [None]):
            saida.append((a, f"{a.base}_{p}.json" if p else f"{a.base}.json", p))
    return saida


def limpo(v):
    """Tipos do DuckDB/Arrow para JSON: Decimal vira float; NaN e infinito viram null (JSON não tem NaN)."""
    if isinstance(v, dict):
        return {k: limpo(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [limpo(x) for x in v]
    if isinstance(v, Decimal):
        v = float(v)
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return v


def texto_json(dado: dict) -> str:
    """UTF-8 sem escape, minificado, sem NaN."""
    return json.dumps(dado, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def conectar(cfg: dict):
    """Conexão com as tabelas gravadas da gold e os parâmetros das métricas (para o SQL ler getvariable)."""
    con = conectar_duckdb(cfg)
    build.configurar_metricas(con, cfg)
    for nome, tipo, _ in build.METRICAS:
        if tipo in build.GRAVADAS:
            registrar_delta(con, nome, caminho_tabela(cfg, "gold", f"metrics/{nome}"))
    return con


def consultar(con, sql: str) -> tuple[list[str], list[dict]]:
    cur = con.execute(sql)
    colunas = [d[0] for d in cur.description]
    return colunas, [dict(zip(colunas, limpo(list(l)))) for l in cur.fetchall()]


def linhas_do_arquivo(con, a: Arquivo, periodo: str | None) -> tuple[list[str], list[dict]]:
    if periodo:
        con.execute("SET VARIABLE periodo = ?::VARCHAR", [periodo])
    return consultar(con, (EXPORT_SQL / f"{a.base}.sql").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- manifest

def fontes_versoes(cfg: dict) -> dict[str, int]:
    return {t: DeltaTable(str(caminho_tabela(cfg, "silver", t))).version() for t in cfg["gold"]["fontes"].values()}


def versao_da_ultima_gold(cfg: dict) -> int | None:
    """Versão da fonte principal que o último build da gold com sucesso leu (controle da gold)."""
    caminho = caminho_tabela(cfg, "gold", build.CONTROLE)
    if not eh_delta(caminho):
        return None
    linhas = [l for l in DeltaTable(str(caminho)).to_pyarrow_table().to_pylist() if l["status"] == "sucesso"]
    return max(linhas, key=lambda l: l["processado_em"])["versao_fonte"] if linhas else None


def git(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def montar_manifest(con, cfg: dict, pasta: Path, arquivos, versoes: dict) -> dict:
    status = git("status", "--porcelain")
    return {
        "versao_contrato": str(cfg["gold"]["exportacao"]["versao_contrato"]),
        "gerado_em": datetime.now(ZoneInfo(cfg["bronze"]["fuso"])).isoformat(timespec="seconds"),
        "commit": git("rev-parse", "HEAD"),
        "commit_sujo": None if status is None else bool(status),
        "fontes_versoes": versoes,
        # muda quando a silver muda: o consumidor sabe se a base é a mesma
        "base_hash": hashlib.sha256(json.dumps(versoes, sort_keys=True).encode()).hexdigest()[:12],
        "pipeline_etapas": os.environ.get("PIPELINE_ETAPAS"),
        "periodos": [{"periodo": p, "inicio": i, "fim": f} for p, i, f in con.execute(
            "SELECT period, day_start, day_end FROM dim_period ORDER BY position").fetchall()],
        "arquivos": [{"nome": nome, "bytes": (pasta / nome).stat().st_size,
                      "sha256": hashlib.sha256((pasta / nome).read_bytes()).hexdigest(),
                      "linhas": len(json.loads((pasta / nome).read_text(encoding="utf-8"))["linhas"])}
                     for _, nome, _ in arquivos],
    }


# ---------------------------------------------------------------- validação

def validar(pasta: Path, cfg: dict) -> list[str]:
    """Contrato de cada arquivo, grão sem repetição, linhas esperadas, manifest (lista, bytes, sha256, linhas) e
    orçamento de bytes. Devolve a lista de erros."""
    from jsonschema import Draft202012Validator

    erros = []
    esperados = {nome: a for a, nome, _ in nomes_arquivos(cfg)}
    contratos = {nome: a.contrato for nome, a in esperados.items()} | {"manifest.json": "manifest"}
    for nome, contrato in contratos.items():
        caminho = pasta / nome
        if not caminho.exists():
            erros.append(f"{nome}: arquivo não existe")
            continue
        dado = json.loads(caminho.read_text(encoding="utf-8"))
        schema = json.loads((cfg["paths"]["contratos"] / f"{contrato}.schema.json").read_text(encoding="utf-8"))
        for e in Draft202012Validator(schema).iter_errors(dado):
            onde = "/".join(str(p) for p in e.absolute_path)
            erros.append(f"{nome}: {onde or '(raiz)'}: {e.message[:200]}")
        if nome == "manifest.json":
            continue
        a = esperados[nome]
        vistos = [tuple(l.get(c) for c in a.chave) for l in dado["linhas"]]
        if len(vistos) != len(set(vistos)):
            erros.append(f"{nome}: linhas repetidas no grão {a.chave}")
        if a.linhas is not None and len(vistos) != a.linhas:
            erros.append(f"{nome}: {len(vistos)} linhas, esperado {a.linhas}")
    manifest = pasta / "manifest.json"
    if manifest.exists():
        m = json.loads(manifest.read_text(encoding="utf-8"))
        listados = {i["nome"] for i in m["arquivos"]}
        erros += [f"{n}: fora do manifest" for n in esperados if n not in listados]
        for i in m["arquivos"]:
            conteudo = (pasta / i["nome"]).read_bytes() if (pasta / i["nome"]).exists() else None
            if conteudo is None or (len(conteudo), hashlib.sha256(conteudo).hexdigest(),
                                    len(json.loads(conteudo)["linhas"])) != (i["bytes"], i["sha256"], i["linhas"]):
                erros.append(f"{i['nome']}: diferente do manifest (bytes, sha256 ou linhas)")
        limite = cfg["gold"]["exportacao"].get("limite_bytes")
        total = sum(i["bytes"] for i in m["arquivos"])
        if limite and total > limite:
            erros.append(f"orçamento: {total:,} bytes, acima de {limite:,}")
    sobrando = {p.name for p in pasta.glob("*.json")} - set(contratos)
    erros += [f"{n}: arquivo fora do contrato" for n in sorted(sobrando)]
    return erros


# ---------------------------------------------------------------- execução

def exportar(cfg: dict) -> int:
    """Grava tudo numa pasta temporária, valida e só então troca a pasta de saída. 0 = sucesso, 1 = erro."""
    destino: Path = cfg["paths"]["export"]
    faltando = [f"metrics/{n}" for n, t, _ in build.METRICAS
                if t in build.GRAVADAS and not eh_delta(caminho_tabela(cfg, "gold", f"metrics/{n}"))]
    if faltando:
        print(f"A gold não está pronta (faltam: {', '.join(faltando)}): rode `python -m src.gold.build` antes.")
        return 1
    versoes = fontes_versoes(cfg)
    lida = versao_da_ultima_gold(cfg)
    atual = versoes[cfg["gold"]["fontes"][cfg["gold"]["fonte_principal"]]]
    if lida != atual:
        print(f"A gold foi construída com a fonte na versão {lida}, mas a silver está na {atual}: "
              "rode `python -m src.gold.build`.")
        return 1

    temporaria = destino.with_name(destino.name + ".tmp")
    shutil.rmtree(temporaria, ignore_errors=True)
    temporaria.mkdir(parents=True)
    arquivos = nomes_arquivos(cfg)
    con = conectar(cfg)
    try:
        for a, nome, periodo in arquivos:
            colunas, linhas = linhas_do_arquivo(con, a, periodo)
            grao = f"{a.grao}; período {periodo}" if periodo else a.grao
            # Arquivo sem nenhuma linha continua válido: o contrato exige "linhas" (lista vazia), e quem lê sabe
            # que não há dado (não que o arquivo quebrou). Num formato com "colunas", grave as colunas mesmo vazio.
            dado = {"grao": grao, "linhas": linhas}
            (temporaria / nome).write_text(texto_json(dado), encoding="utf-8", newline="\n")
            print(f"  {nome:<40} {len(linhas):>7,} linhas {(temporaria / nome).stat().st_size:>10,} bytes")
        manifest = montar_manifest(con, cfg, temporaria, arquivos, versoes)
    finally:
        con.close()
    (temporaria / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8", newline="\n")

    erros = validar(temporaria, cfg)
    if erros:
        for e in erros:
            print("ERRO", e)
        shutil.rmtree(temporaria)
        print(f"\nExportação cancelada: {len(erros)} erro(s). A pasta {destino} ficou como estava.")
        return 1
    antiga = destino.with_name(destino.name + ".old")
    shutil.rmtree(antiga, ignore_errors=True)
    if destino.exists():
        destino.rename(antiga)
    temporaria.rename(destino)
    shutil.rmtree(antiga, ignore_errors=True)
    print(f"\n{len(arquivos)} arquivos + manifest validados contra o contrato {manifest['versao_contrato']} em {destino}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Exporta os JSONs do consumidor a partir da gold.")
    parser.add_argument("--config", help="caminho do config.yaml (padrão: config.yaml da raiz)")
    args = parser.parse_args(argv)
    return exportar(carregar_config(args.config))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
