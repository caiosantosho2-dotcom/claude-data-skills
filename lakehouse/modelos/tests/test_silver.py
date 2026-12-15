"""Testes da silver (src/silver/build.py) com as regras do config.example.yaml.

Modelo da skill /lakehouse. Origem: C:\\Dashboard_Lakehouse\\tests\\test_silver.py (commit 6a3b3c8).
O que adaptar: nomes das tabelas (orders, entity, fact_orders, dim_entity) e os casos de CSVS/MOTIVOS no conftest.
Um teste por regra global (ordem dos motivos, texto original nos rejeitados, bronze = clean + rejeitadas, limite,
membro -1, órfãos, idempotência). As regras específicas ganham um caso cada no CSV mínimo.
"""
from __future__ import annotations

import pyarrow as pa

from src.bronze import ingest
from src.comum import caminho_tabela, carregar_config, conectar_duckdb, eh_delta, ler_delta
from src.silver import build
from tests.conftest import AGORA, MOTIVOS, montar_config


def preparar(config) -> dict:
    cfg = carregar_config(config)
    assert ingest.executar(cfg, agora=AGORA) == 0
    return cfg


def linhas(cfg, tabela) -> list[dict]:
    return ler_delta(conectar_duckdb(cfg), caminho_tabela(cfg, "silver", tabela)).to_arrow_table().to_pylist()


def ordenado(cfg, tabela) -> list[tuple]:
    """Conteúdo ordenado: a leitura Delta não garante a ordem das linhas."""
    return sorted(tuple(sorted((k, str(v)) for k, v in l.items() if k != "_processado_em")) for l in linhas(cfg, tabela))


def test_cada_regra_pega_a_linha_certa_na_ordem(config):
    cfg = preparar(config)
    assert build.executar(cfg, agora=AGORA) == 0
    assert {r["ORDER_ID"]: r["_regra"] for r in linhas(cfg, "_rejected/orders")} == MOTIVOS


def test_rejeitadas_guardam_o_texto_original(config):
    cfg = preparar(config)
    build.executar(cfg, agora=AGORA)
    r = next(r for r in linhas(cfg, "_rejected/orders") if r["ORDER_ID"] == "4")
    assert r["ENTITY_ID"] == "abc"
    esquema = ler_delta(conectar_duckdb(cfg), caminho_tabela(cfg, "silver", "_rejected/orders")).to_arrow_table().schema
    assert pa.types.is_string(esquema.field("AMOUNT").type) or pa.types.is_large_string(esquema.field("AMOUNT").type)


def test_bronze_igual_clean_mais_rejeitadas(config):
    cfg = preparar(config)
    build.executar(cfg, agora=AGORA)
    reg = {r["tabela"]: r for r in linhas(cfg, build.CONTROLE)}["clean/orders"]
    assert reg["linhas_entrada"] == reg["linhas_saida"] + reg["linhas_rejeitadas"] == 10
    assert reg["linhas_rejeitadas"] == len(MOTIVOS)


def test_rejeicao_acima_do_limite_para_e_nao_monta_a_context(tmp_path):
    cfg = preparar(montar_config(tmp_path, limite_rejeicao=0.01))
    assert build.executar(cfg, agora=AGORA) == 1
    assert eh_delta(caminho_tabela(cfg, "silver", "_rejected/orders"))       # fica para investigar
    assert not eh_delta(caminho_tabela(cfg, "silver", "context/sales/fact_orders"))


def test_dimensao_tem_membro_desconhecido_e_unknown(config):
    cfg = preparar(config)
    build.executar(cfg, agora=AGORA)
    dim = {l["entity_id"]: l for l in linhas(cfg, "context/product/dim_entity")}
    assert dim[-1]["category"] == "UNKNOWN" and dim[-1]["is_regular"] is None
    assert dim[12]["category"] == "UNKNOWN"
    assert dim[11]["is_regular"] is False and dim[10]["is_regular"] is True


def test_fato_tem_o_grao_da_clean(config):
    cfg = preparar(config)
    build.executar(cfg, agora=AGORA)
    assert len(linhas(cfg, "context/sales/fact_orders")) == len(linhas(cfg, "clean/orders")) == 4


def test_orfao_vai_para_o_menos_1_e_acima_do_limite_para(tmp_path):
    csvs = {"orders.csv": ["ORDER_ID,ENTITY_ID,DAY,QUANTITY,AMOUNT", "1,10,1,1,1.00", "2,10,1,1,1.00",
                           "3,99,1,1,1.00"],                           # 99 não está no cadastro: 1 de 3 = 33%
            "entity.csv": ["ENTITY_ID,CATEGORY,DESCRIPTION", "10,FOOD,x"]}
    cfg = preparar(montar_config(tmp_path / "a", csvs, limite_rejeicao=0.5))
    assert build.executar(cfg, agora=AGORA) == 0
    assert {l["order_id"]: l["entity_id"] for l in linhas(cfg, "context/sales/fact_orders")}[3] == -1
    cfg = preparar(montar_config(tmp_path / "b", csvs, limite_rejeicao=0.2))
    assert build.executar(cfg, agora=AGORA) == 1
    assert not eh_delta(caminho_tabela(cfg, "silver", "context/sales/fact_orders"))


def test_idempotencia_duas_execucoes_iguais(config):
    cfg = preparar(config)
    build.executar(cfg, agora=AGORA)
    antes = {t: ordenado(cfg, t) for t in ("clean/orders", "_rejected/orders", "context/sales/fact_orders")}
    build.executar(cfg, agora=AGORA)
    assert {t: ordenado(cfg, t) for t in antes} == antes
