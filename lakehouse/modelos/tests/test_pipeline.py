"""Testes do comando único `python -m src.pipeline` (ordem, parada no erro, --etapas, resumo).

Modelo da skill /lakehouse. Origem: C:\\Dashboard_Lakehouse\\tests\\test_pipeline.py (commit 6a3b3c8).
Os processos são SIMULADOS: cada etapa já tem os seus testes; aqui só se testa o orquestrador.
O que adaptar: a lista de módulos esperados, se ETAPAS mudar.
"""
from __future__ import annotations

import json
import sys

import pytest

from src import pipeline
from tests.conftest import montar_config


def simular(monkeypatch, codigos: dict[str, int]) -> list[list[str]]:
    """Troca o subprocess.run: guarda os comandos das etapas e devolve o código pedido (padrão 0). As chamadas ao
    registro de rodadas vão para `simular.registros`."""
    chamadas, registros = [], []

    def falso(comando, cwd, env=None):
        if comando[2] == pipeline.REGISTRO:
            registros.append(json.loads(comando[comando.index("--registro") + 1]))
            return type("R", (), {"returncode": codigos.get(pipeline.REGISTRO, 0)})()
        chamadas.append(comando)
        return type("R", (), {"returncode": codigos.get(comando[2], 0)})()

    monkeypatch.setattr(pipeline.subprocess, "run", falso)
    simular.registros = registros
    return chamadas


def test_roda_as_etapas_em_ordem_cada_uma_num_processo(monkeypatch, capsys):
    chamadas = simular(monkeypatch, {})
    assert pipeline.main([]) == 0
    assert chamadas == [[sys.executable, "-m", m] for _, _, m in pipeline.ETAPAS]
    assert [r["etapa"] for r in simular.registros] == pipeline.CHAVES
    assert "Resumo do pipeline" in capsys.readouterr().out


def test_para_no_primeiro_erro_com_codigo_1(monkeypatch, capsys):
    chamadas = simular(monkeypatch, {"src.silver.build": 1})
    assert pipeline.main([]) == 1
    assert [c[2] for c in chamadas] == ["src.bronze.ingest", "src.silver.build"]
    saida = capsys.readouterr().out
    assert "não rodou" in saida and "parou no primeiro erro" in saida


def test_falha_no_registro_para_o_pipeline(monkeypatch):
    simular(monkeypatch, {pipeline.REGISTRO: 1})
    assert pipeline.main([]) == 1


def test_etapas_rodam_na_ordem_do_pipeline_e_nao_na_digitada():
    assert pipeline.escolher("reconcile, gold") == ["gold", "reconcile"]
    assert pipeline.escolher(None) == pipeline.CHAVES
    with pytest.raises(ValueError):
        pipeline.escolher("gold,ouro")


def test_pular_camada_sem_tabelas_no_lake_nao_roda_nada(monkeypatch, tmp_path, capsys):
    chamadas = simular(monkeypatch, {})
    config = montar_config(tmp_path)            # lake vazio
    assert pipeline.main(["--config", str(config), "--etapas", "gold"]) == 1
    assert chamadas == [] and "Nada rodou" in capsys.readouterr().out
