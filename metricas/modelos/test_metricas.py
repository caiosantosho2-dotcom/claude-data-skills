"""Testes da camada de métricas, da exportação e da conferência.

Modelo da skill /metricas. Origem: C:\\Dashboard_Lakehouse\\tests\\test_gold.py (commit 6a3b3c8): testes
test_uma_definicao_por_metrica_nenhuma_conta_fora_das_macros, test_macros_casos_feitos_a_mao,
test_toda_tabela_da_gold_tem_grao_declarado, test_json_invalido_termina_com_1_e_a_pasta_antiga_fica,
test_exportacao_sem_metrica_no_codigo_so_renomeia_e_arredonda e test_igualdade_da_conferencia.
Copiar para tests/test_metricas.py. O que adaptar: os casos das macros (os do projeto), o número exportado comparado
no teste de "só arredonda" e os nomes (kpi_period, kpis). Os testes com lake usam o conftest da skill /lakehouse
(CSVs mínimos + config.example.yaml real).
Regra do Caio: rodar uma vez, no fim da tarefa.
"""
from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path

import duckdb
import pytest

from src.bronze import ingest
from src.comum import caminho_tabela, carregar_config, conectar_duckdb, ler_delta
from src.gold import build, export, reconcile
from src.silver import build as silver
from tests.conftest import AGORA, montar_config

RAIZ = Path(__file__).resolve().parents[1]
EXPORT_SQL = RAIZ / "sql" / "gold" / "export"


def sem_comentarios(arquivo: Path) -> str:
    return "\n".join(l.split("--")[0] for l in arquivo.read_text(encoding="utf-8").splitlines())


# ---------------------------------------------------------------- regras de texto (não precisam de lake)

def test_uma_definicao_por_metrica_nenhuma_divisao_fora_das_macros():
    # Toda razão passa por uma macro de sql/gold/metricas.sql: nenhuma divisão escrita nos SQL das métricas.
    for arquivo in sorted(build.METRICS_SQL.glob("*.sql")):
        assert "/" not in sem_comentarios(arquivo), arquivo.name


def test_exportacao_so_renomeia_arredonda_e_ordena():
    # Nenhuma conta no SQL de exportação: nada de agregação nem divisão.
    for arquivo in sorted(EXPORT_SQL.glob("*.sql")):
        codigo = sem_comentarios(arquivo).lower()
        assert "/" not in codigo, arquivo.name
        assert not re.search(r"\b(sum|count|avg|min|max|median|quantile\w*)\s*\(", codigo), arquivo.name


def test_metricas_declaradas_num_lugar_so():
    nomes = [n for n, _, _ in build.METRICAS]
    arquivos = {p.stem for p in build.METRICS_SQL.glob("*.sql")}
    assert set(nomes) == arquivos, "todo SQL de métrica está em METRICAS, e vice-versa"
    for nome, tipo, grao in build.METRICAS:
        if tipo in build.GRAVADAS:
            assert not nome.startswith("_") and grao, f"{nome}: gravada precisa de nome sem '_' e grão declarado"
        else:
            assert nome.startswith("_") or tipo == "checagem", f"{nome}: auxiliar começa com '_'"


def test_macros_casos_feitos_a_mao():
    con = duckdb.connect()
    con.execute(build.MACROS_SQL.read_text(encoding="utf-8"))
    casos = {
        "avg_ticket(30, 4)": 7.5,
        "avg_ticket(30, 0)": None,                  # divisão por zero = nulo
        "growth(110, 100)": 0.1,
        "growth(5, 0)": None,
        "share(1, 4)": 0.25,
        "items_per_order(9, 3)": 3.0,
    }
    for expressao, esperado in casos.items():
        valor = con.execute(f"SELECT {expressao}").fetchall()[0][0]
        assert (valor is None) if esperado is None else abs(float(valor) - esperado) < 1e-12, expressao


def test_igualdade_da_conferencia():
    assert reconcile.igual(7, 7.0)
    assert not reconcile.igual(True, 1)
    assert not reconcile.igual({"a": 1, "b": 2}, {"b": 2, "a": 1})   # ordem das colunas faz parte do contrato


# ---------------------------------------------------------------- com lake (gold construída uma vez)

@pytest.fixture(scope="module")
def pronto(tmp_path_factory) -> dict:
    cfg = carregar_config(montar_config(tmp_path_factory.mktemp("gold")))
    cfg["paths"]["contratos"] = RAIZ / "contracts"
    assert ingest.executar(cfg, agora=AGORA) == 0
    assert silver.executar(cfg, agora=AGORA) == 0
    assert build.executar(cfg, "metricas", agora=AGORA) == 0
    assert export.exportar(cfg) == 0
    return cfg


def ler(cfg, tabela) -> list[dict]:
    return ler_delta(conectar_duckdb(cfg), caminho_tabela(cfg, "gold", tabela)).to_arrow_table().to_pylist()


def test_grao_unico_e_sem_nulos(pronto):
    for nome, tipo, grao in build.METRICAS:
        if tipo in build.GRAVADAS:
            chaves = [tuple(l[c] for c in grao) for l in ler(pronto, f"metrics/{nome}")]
            assert len(chaves) == len(set(chaves)) and all(None not in k for k in chaves), nome


def test_exportado_e_o_valor_da_gold_arredondado(pronto):
    gold = {(l["period"], l["category"]): l for l in ler(pronto, "metrics/kpi_period")}
    for periodo in export.periodos(pronto):
        for l in json.loads((pronto["paths"]["export"] / f"kpis_{periodo}.json").read_text(encoding="utf-8"))["linhas"]:
            g = gold[(periodo, l["categoria"])]
            assert l["ticket_medio"] == (None if g["avg_ticket"] is None else round(g["avg_ticket"], 2))


def test_json_invalido_termina_com_1_e_a_pasta_antiga_fica(pronto, monkeypatch, capsys):
    pasta = pronto["paths"]["export"]
    antes = {p.name: p.read_bytes() for p in pasta.glob("*.json")}
    monkeypatch.setattr(export, "ARQUIVOS", [dataclasses.replace(export.ARQUIVOS[0], grao=""), *export.ARQUIVOS[1:]])
    assert export.exportar(pronto) == 1                     # grao vazio fere o contrato (minLength 1)
    assert "grao" in capsys.readouterr().out
    assert {p.name: p.read_bytes() for p in pasta.glob("*.json")} == antes
    assert not any(pasta.parent.glob("*.tmp"))


def test_gold_identica_entre_rodadas(pronto):
    antes = {n: sorted(map(repr, ler(pronto, f"metrics/{n}"))) for n, t, _ in build.METRICAS if t in build.GRAVADAS}
    assert build.executar(pronto, "metricas", agora=AGORA) == 0
    depois = {n: sorted(map(repr, ler(pronto, f"metrics/{n}"))) for n in antes}
    assert depois == antes
