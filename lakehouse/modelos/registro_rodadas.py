"""Registro de rodadas do pipeline: uma linha por etapa de cada rodada em `lake/_controle/pipeline_runs`.

Modelo da skill /lakehouse. Origem: C:\\Dashboard_Lakehouse\\src\\registro_rodadas.py (commit 6a3b3c8), decisão G60.
Copiar para src/registro_rodadas.py. O que adaptar:
- CONTROLES: para cada etapa que grava linhas, (camada, tabela de controle, coluna de hora, coluna de linhas);
- MANIFEST: caminho do manifest da exportação (ou None se o projeto não exporta).

O `python -m src.pipeline` chama este módulo num processo próprio ao fim de cada etapa, inclusive quando ela falha,
para o processo que orquestra continuar leve (ele não importa pyarrow nem deltalake). Uso interno:

    python -m src.registro_rodadas --registro '<json>' [--config caminho]

O JSON traz rodada_id, etapas_rodada, etapa, inicio e fim (ISO 8601 com fuso), status e codigo_saida. Este módulo
acrescenta a duração, as linhas gravadas (lidas do controle da própria etapa, só desta rodada: hora >= início e status
sucesso) e o commit do repositório (com "sujo" = há mudança não commitada), e faz append.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.compute as pc
from deltalake import DeltaTable, write_deltalake

from src.comum import RAIZ, caminho_tabela, carregar_config, eh_delta

CAMADA = "_controle"
TABELA = "pipeline_runs"
# etapa -> (camada, tabela de controle, coluna de hora, coluna de linhas)
CONTROLES = {
    "bronze": ("bronze", "_controle_cargas", "carregado_em", "linhas_gravadas"),
    "silver": ("silver", "_controle_silver", "processado_em", "linhas_saida"),
    "gold": ("gold", "_controle_gold", "processado_em", "linhas"),
}
MANIFEST = ("export", "manifest.json")   # (chave em paths, arquivo); None se o projeto não exporta


def esquema(fuso: str) -> pa.Schema:
    return pa.schema([
        ("rodada_id", pa.string()),
        ("etapas_rodada", pa.string()),
        ("etapa", pa.string()),
        ("inicio", pa.timestamp("us", tz=fuso)),
        ("fim", pa.timestamp("us", tz=fuso)),
        ("duracao_s", pa.float64()),
        ("status", pa.string()),
        ("codigo_saida", pa.int64()),
        ("linhas_gravadas", pa.int64()),
        ("commit", pa.string()),
        ("commit_sujo", pa.bool_()),
    ])


def commit() -> tuple[str | None, bool | None]:
    """Commit do repositório e se há mudança não commitada; (None, None) se o git não responder."""
    try:
        def git(*args: str) -> str:
            return subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True,
                                  check=True).stdout.strip()
        return git("rev-parse", "HEAD"), bool(git("status", "--porcelain"))
    except (OSError, subprocess.CalledProcessError):
        return None, None


def linhas_gravadas(cfg: dict, etapa: str, inicio: datetime, status: str) -> int | None:
    """Linhas que a etapa gravou nesta rodada, pelo controle dela; None quando a etapa não grava linhas."""
    if etapa in CONTROLES:
        camada, controle, coluna_hora, coluna_linhas = CONTROLES[etapa]
        caminho = caminho_tabela(cfg, camada, controle)
        if not eh_delta(caminho):
            return 0
        t = DeltaTable(str(caminho)).to_pyarrow_table(columns=[coluna_hora, coluna_linhas, "status"])
        filtro = pc.and_(pc.greater_equal(t[coluna_hora], pa.scalar(inicio, t.schema.field(coluna_hora).type)),
                         pc.equal(t["status"], "sucesso"))
        return int(pc.sum(t.filter(filtro)[coluna_linhas]).as_py() or 0)
    if etapa == "export" and status == "sucesso" and MANIFEST:
        manifest = cfg["paths"][MANIFEST[0]] / MANIFEST[1]
        if not manifest.is_file():
            return None
        m = json.loads(manifest.read_text(encoding="utf-8"))
        if datetime.fromisoformat(m["gerado_em"]) < inicio.replace(microsecond=0):
            return None          # manifest de uma rodada anterior: a exportação não trocou a pasta
        return sum(a["linhas"] for a in m["arquivos"])
    return None


def registrar(cfg: dict, registro: dict) -> dict:
    """Monta a linha da etapa e faz append em lake/_controle/pipeline_runs. Devolve a linha gravada."""
    fuso = ZoneInfo(cfg["bronze"]["fuso"])
    inicio = datetime.fromisoformat(registro["inicio"]).astimezone(fuso)
    fim = datetime.fromisoformat(registro["fim"]).astimezone(fuso)
    hash_commit, sujo = commit()
    linha = {
        "rodada_id": registro["rodada_id"],
        "etapas_rodada": registro["etapas_rodada"],
        "etapa": registro["etapa"],
        "inicio": inicio,
        "fim": fim,
        "duracao_s": round((fim - inicio).total_seconds(), 3),
        "status": registro["status"],
        "codigo_saida": registro["codigo_saida"],
        "linhas_gravadas": linhas_gravadas(cfg, registro["etapa"], inicio, registro["status"]),
        "commit": hash_commit,
        "commit_sujo": sujo,
    }
    tabela = pa.Table.from_pylist([linha], schema=esquema(cfg["bronze"]["fuso"]))
    write_deltalake(str(caminho_tabela(cfg, CAMADA, TABELA)), tabela, mode="append")
    return linha


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Grava uma linha em lake/_controle/pipeline_runs (uso do pipeline).")
    parser.add_argument("--registro", required=True, help="JSON da etapa")
    parser.add_argument("--config", help="caminho do config.yaml (padrão: config.yaml da raiz)")
    args = parser.parse_args(argv)
    try:
        registrar(carregar_config(args.config), json.loads(args.registro))
    except Exception as e:   # o pipeline mostra a mensagem e para com código 1
        print(f"Falha ao gravar o registro da rodada: {type(e).__name__}: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
