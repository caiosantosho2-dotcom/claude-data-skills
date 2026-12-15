"""CSVs mínimos e um lake temporário para os testes (nunca a base real).

Modelo da skill /lakehouse. Origem: C:\\Dashboard_Lakehouse\\tests\\conftest.py e test_silver.py (commit 6a3b3c8).
O que adaptar: CSVS (no formato dos arquivos do projeto, uma linha por caso que uma regra tem de pegar) e MOTIVOS
(a linha -> o motivo esperado). O config dos testes é o config.example.yaml DE VERDADE, só com os caminhos trocados:
assim o teste confere as regras que o projeto declarou, e não uma cópia delas.

Por que CSVs mínimos: cada linha é um caso escolhido à mão (o resultado é conhecido antes de rodar), os testes rodam
em segundos e não dependem da base real, que fica fora do git (a CI não a tem).
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import yaml

from src.comum import carregar_config

RAIZ = Path(__file__).resolve().parents[1]
AGORA = datetime(2026, 1, 15, 10, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
DATA_CARGA = "2026-01-15"

# Valores escolhidos para provar que a bronze não converte nada (notação científica, texto com vírgula entre aspas)
# e para que cada regra da silver tenha a sua linha.
CSVS = {
    "orders.csv": [
        "ORDER_ID,ENTITY_ID,DAY,QUANTITY,AMOUNT",
        "1,10,1,2,3.50",        # aceita
        "2,10,5,1,0",           # aceita, is_free_item
        "3,11,7,1,2.00",        # aceita (entidade fora da lista regular)
        "4,abc,1,1,1.00",       # invalid_number
        "5,,1,1,1.00",          # null_key
        "6,10,999,1,1.00",      # out_of_range
        "7,10,2,1,-1.00",       # negative_amount
        "8,10,2,0,1.00",        # quantity_zero
        "9,10,999,0,-5",        # falha em 3 regras: vale a PRIMEIRA (out_of_range)
        "10,12,3,1,5.55E-17",   # aceita; texto preservado na bronze
    ],
    "entity.csv": [
        "ENTITY_ID,CATEGORY,DESCRIPTION",
        '10,FOOD,"Arroz, 5kg"',
        "11,SERVICE,Taxa",
        "12,,Sem categoria",    # categoria vazia -> UNKNOWN na dimensão
    ],
}
MOTIVOS = {"4": "invalid_number", "5": "null_key", "6": "out_of_range", "7": "negative_amount",
           "8": "quantity_zero", "9": "out_of_range"}


def escrever_csvs(raw: Path, csvs: dict[str, list[str]]) -> None:
    raw.mkdir(exist_ok=True)
    for nome, linhas in csvs.items():
        (raw / nome).write_text("\n".join(linhas) + "\n", encoding="utf-8", newline="")


def montar_config(pasta: Path, csvs: dict[str, list[str]] | None = None, **silver) -> Path:
    """config.example.yaml real com raw/lake em `pasta`, memória pequena e lotes menores que o arquivo (exercita a
    gravação em vários lotes). `silver` sobrescreve chaves da seção silver (ex.: limite_rejeicao=1.0)."""
    real = yaml.safe_load((RAIZ / "config.example.yaml").read_text(encoding="utf-8"))
    real["paths"] = {**real["paths"], "raw": "raw", "lake": "lake"}
    real["duckdb"] = {"memory_limit": "256MB", "threads": 1}
    real["bronze"]["batch_rows"] = 3
    real["silver"]["batch_rows"] = 3
    real["silver"]["limite_rejeicao"] = 1.0   # dados mínimos: quase tudo é caso de rejeição
    real["silver"].update(silver)
    escrever_csvs(pasta / "raw", csvs or CSVS)
    caminho = pasta / "config.yaml"
    caminho.write_text(yaml.safe_dump(real, allow_unicode=True), encoding="utf-8")
    return caminho


@pytest.fixture
def config(tmp_path: Path) -> Path:
    """Config novo por teste (lake vazio)."""
    return montar_config(tmp_path)


@pytest.fixture
def cfg(config: Path) -> dict:
    return carregar_config(config)
