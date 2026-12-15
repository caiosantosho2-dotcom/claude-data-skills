"""Testes da ingestão da bronze (src/bronze/ingest.py).

Modelo da skill /lakehouse. Origem: C:\\Dashboard_Lakehouse\\tests\\test_ingest.py (commit 6a3b3c8).
O que adaptar: os nomes das tabelas e dos valores de CSVS (conftest.py).
"""
from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pyarrow as pa
from deltalake import DeltaTable

from src.bronze import ingest
from src.comum import caminho_tabela, carregar_config, conectar_duckdb, ler_delta
from tests.conftest import AGORA, DATA_CARGA, escrever_csvs

SP = ZoneInfo("America/Sao_Paulo")
RASTREIO = ["_arquivo_origem", "_data_carga", "_carregado_em"]


def ler(cfg, tabela, carga=None) -> pa.Table:
    return ler_delta(conectar_duckdb(cfg), caminho_tabela(cfg, "bronze", tabela), carga=carga).to_arrow_table()


def controle(cfg) -> list[dict]:
    return ler(cfg, ingest.CONTROLE).to_pylist()


def particoes(cfg, tabela) -> list[str]:
    return sorted(p["_data_carga"] for p in DeltaTable(str(caminho_tabela(cfg, "bronze", tabela))).partitions())


def test_carga_feliz_tudo_texto_com_rastreio(cfg):
    assert ingest.executar(cfg, agora=AGORA) == 0
    orders = ler(cfg, "orders", DATA_CARGA)
    assert orders.num_rows == 10
    for col in RASTREIO:
        assert orders.column(col).null_count == 0
    dados = [f for f in orders.schema if f.name not in RASTREIO]
    assert all(pa.types.is_string(f.type) or pa.types.is_large_string(f.type) for f in dados)
    regs = {r["tabela"]: r for r in controle(cfg)}
    assert regs["orders"]["status"] == "sucesso"
    assert regs["orders"]["linhas_lidas"] == regs["orders"]["linhas_gravadas"] == 10


def test_texto_preservado_exatamente(cfg):
    ingest.executar(cfg, agora=AGORA)
    assert "5.55E-17" in {r["AMOUNT"] for r in ler(cfg, "orders").to_pylist()}
    assert "Arroz, 5kg" in {r["DESCRIPTION"] for r in ler(cfg, "entity").to_pylist()}


def test_data_carga_e_o_dia_local_nao_o_de_utc(cfg):
    noite = datetime(2026, 1, 15, 22, 0, tzinfo=SP)          # 01h UTC do dia 16
    assert noite.astimezone(timezone.utc).date().isoformat() == "2026-01-16"
    ingest.executar(cfg, agora=noite.astimezone(timezone.utc))
    assert particoes(cfg, "orders") == ["2026-01-15"]


def test_idempotencia_mesmo_dia(cfg):
    ingest.executar(cfg, agora=AGORA)
    ingest.executar(cfg, agora=AGORA)
    assert ler(cfg, "orders", DATA_CARGA).num_rows == 10
    assert particoes(cfg, "orders") == [DATA_CARGA]
    assert len(controle(cfg)) == 4          # 2 tabelas × 2 execuções: o controle guarda as duas


def test_historico_dois_dias_duas_particoes(cfg):
    ingest.executar(cfg, data_carga="2026-01-14", agora=AGORA)
    ingest.executar(cfg, agora=AGORA)
    assert particoes(cfg, "orders") == ["2026-01-14", DATA_CARGA]
    assert ler(cfg, "orders", "2026-01-14").num_rows == 10


def test_arquivo_faltando_registra_erro_e_segue(cfg):
    (cfg["paths"]["raw"] / "entity.csv").unlink()
    assert ingest.executar(cfg, agora=AGORA) == 1
    regs = {r["tabela"]: r for r in controle(cfg)}
    assert regs["entity"]["status"] == "erro" and "não encontrado" in regs["entity"]["mensagem"]
    assert regs["orders"]["status"] == "sucesso"


def test_colunas_em_outra_ordem_e_erro(config):
    cfg = carregar_config(config)
    escrever_csvs(cfg["paths"]["raw"], {"entity.csv": ["CATEGORY,ENTITY_ID,DESCRIPTION", "FOOD,10,x"]})
    assert ingest.executar(cfg, agora=AGORA) == 1
    regs = {r["tabela"]: r for r in controle(cfg)}
    assert "outra ordem" in regs["entity"]["mensagem"] and regs["entity"]["colunas_esperadas_ok"] is False


def test_so_cabecalho_e_erro(config):
    cfg = carregar_config(config)
    escrever_csvs(cfg["paths"]["raw"], {"entity.csv": ["ENTITY_ID,CATEGORY,DESCRIPTION"]})
    assert ingest.executar(cfg, agora=AGORA) == 1
    assert "só com cabeçalho" in {r["tabela"]: r for r in controle(cfg)}["entity"]["mensagem"]
