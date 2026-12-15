"""Conferência: `python -m src.gold.reconcile` (igualdade, não tolerância).

Modelo da skill /metricas. Origem: C:\\Dashboard_Lakehouse\\src\\gold\\reconcile.py (commit 6a3b3c8), decisões G40,
G44 e regra 3 do CLAUDE.md. Copiar para src/gold/reconcile.py. Ver referencias/conferencia.md e a skill /validar.
O que adaptar:
- CAMINHO_2: para cada gabarito fixo do config, o SQL PRÓPRIO direto da silver (sem macros, sem views da gold) e,
  se quiser, o SQL que lê o mesmo número da gold;
- arquivos sem par no gabarito (novos): confira pelo caminho 2.
Do config: paths.export, paths.gabarito (pasta CONGELADA, fora do git), gold.conferencia.gabaritos ({nome, valor,
casas}) e gold.conferencia.excecoes ({arquivo, coluna, motivo}: a diferença explicada, também registrada no
documento de decisões).

Caminho 1: cada JSON exportado que existe no gabarito é comparado linha a linha, NA ORDEM, valor a valor. A coluna
"pela chave" diz quantas linhas batem independentemente da posição: separa erro de valor de erro de ordem.
Caminho 2: gabaritos fixos recalculados por SQL próprio sobre a silver e comparados nas casas indicadas.
Termina com código 1 se houver diferença sem explicação ou gabarito que não bate.
"""
from __future__ import annotations

import argparse
import json
import sys

from src.comum import caminho_tabela, carregar_config, conectar_duckdb, registrar_delta
from src.gold.export import nomes_arquivos

# nome do gabarito -> (SQL próprio sobre a silver, SQL sobre a gold ou None). O SQL próprio NÃO usa as macros nem
# as views da gold: se usasse, conferiria a conta com ela mesma. Aqui a divisão é escrita à mão, de propósito.
CAMINHO_2 = {
    "ticket_medio_base": (
        "SELECT sum(amount)::DOUBLE / count(DISTINCT order_id) FROM fact_orders WHERE is_regular",
        "SELECT avg_ticket FROM kpi_period WHERE period = 'base' AND category = 'todos'",
    ),
}


# ---------------------------------------------------------------- caminho 1

def igual(a, b) -> bool:
    """Igualdade exata de valores JSON. 7 = 7.0, mas booleano só é igual a booleano (no Python, True == 1)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return list(a) == list(b) and all(igual(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(igual(x, y) for x, y in zip(a, b))
    return a == b


def comparar_linhas(exportadas: list[dict], publicadas: list[dict], chave: tuple[str, ...]) -> dict:
    """Linha i com linha i (a ordem faz parte do contrato). Diferenças célula a célula e, para diagnóstico, quantas
    linhas batem pela chave do grão independentemente da posição."""
    diferencas = []   # (linha, coluna, publicado, exportado)
    iguais = 0
    for i in range(max(len(exportadas), len(publicadas))):
        e = exportadas[i] if i < len(exportadas) else None
        p = publicadas[i] if i < len(publicadas) else None
        if e is None or p is None:
            diferencas.append((i, "(linha)", "ausente" if p is None else "presente", "ausente" if e is None else "presente"))
            continue
        cols = [c for c in dict.fromkeys([*p, *e]) if c not in e or c not in p or not igual(e[c], p[c])]
        if list(e) != list(p) and not cols:
            cols = ["(ordem das colunas)"]
        diferencas += [(i, c, p.get(c, "ausente"), e.get(c, "ausente")) for c in cols]
        iguais += not cols
    por_chave = None
    if chave:
        idx = {tuple(json.dumps(l.get(c), ensure_ascii=False) for c in chave): l for l in publicadas}
        por_chave = sum(1 for l in exportadas
                        if igual(idx.get(tuple(json.dumps(l.get(c), ensure_ascii=False) for c in chave)), l))
    return {"iguais": iguais, "diferencas": diferencas, "iguais_pela_chave": por_chave}


def explicada(arquivo: str, coluna: str, excecoes: list[dict]) -> str | None:
    """Exceção no formato único das skills /validar e /metricas: verificacao, coluna (opcional), decisao, motivo."""
    for x in excecoes:
        col = x.get("coluna")
        if x["verificacao"] == arquivo and (not col or coluna == col or coluna.startswith(col + ".")):
            return f"{x.get('decisao', '?')}: {x['motivo']}"
    return None


def caminho_1(cfg: dict) -> list[dict]:
    excecoes = cfg["gold"].get("conferencia", {}).get("excecoes") or []
    saida = []
    for a, nome, _ in nomes_arquivos(cfg):
        publicado = cfg["paths"]["gabarito"] / nome
        if not publicado.exists():
            continue   # arquivo novo, sem par no gabarito: conferir pelo caminho 2
        exp = json.loads((cfg["paths"]["export"] / nome).read_text(encoding="utf-8"))
        pub = json.loads(publicado.read_text(encoding="utf-8"))
        r = comparar_linhas(exp["linhas"], pub["linhas"], a.chave)
        if exp.get("grao") != pub.get("grao"):
            r["diferencas"].insert(0, (-1, "(cabeçalho) grao", pub.get("grao"), exp.get("grao")))
        sem = [d for d in r["diferencas"] if not explicada(nome, d[1], excecoes)]
        saida.append({"arquivo": nome, "publicado": len(pub["linhas"]), "exportado": len(exp["linhas"]), **r,
                      "sem_explicacao": sem,
                      "motivos": sorted({explicada(nome, d[1], excecoes) for d in r["diferencas"]} - {None})})
    return saida


# ---------------------------------------------------------------- caminho 2

def caminho_2(cfg: dict) -> list[tuple]:
    """(nome, esperado, SQL próprio, gold, ok) para cada gabarito fixo do config."""
    con = conectar_duckdb(cfg)
    for nome, tabela in cfg["gold"]["fontes"].items():
        registrar_delta(con, nome, caminho_tabela(cfg, "silver", tabela))
    # As macros NÃO entram no caminho 2. A gold é registrada só para comparar o número que ela gravou.
    from src.gold import build
    for nome, tipo, _ in build.METRICAS:
        if tipo in build.GRAVADAS:
            registrar_delta(con, nome, caminho_tabela(cfg, "gold", f"metrics/{nome}"))
    saida = []
    for g in cfg["gold"].get("conferencia", {}).get("gabaritos") or []:
        if g["nome"] not in CAMINHO_2:
            saida.append((g["nome"], g["valor"], "sem SQL próprio", None, False))
            continue
        sql_proprio, sql_gold = CAMINHO_2[g["nome"]]
        proprio = con.execute(sql_proprio).fetchall()[0][0]
        gold = con.execute(sql_gold).fetchall()[0][0] if sql_gold else None
        casas = int(g["casas"])
        ok = proprio is not None and round(float(proprio), casas) == round(float(g["valor"]), casas) \
            and (gold is None or round(float(gold), casas) == round(float(g["valor"]), casas))
        saida.append((g["nome"], g["valor"], None if proprio is None else round(float(proprio), casas),
                      None if gold is None else round(float(gold), casas), ok))
    con.close()
    return saida


# ---------------------------------------------------------------- execução

def conferir(cfg: dict) -> int:
    if not (cfg["paths"]["export"] / "manifest.json").exists():
        print(f"Não há exportação em {cfg['paths']['export']}: rode `python -m src.gold.export` antes.")
        return 1
    if not cfg["paths"]["gabarito"].is_dir():
        print(f"O gabarito congelado não existe em {cfg['paths']['gabarito']}: recrie-o (ver CLAUDE.md). "
              "Sem gabarito a conferência não passa.")
        return 1
    print("Caminho 1: exportado × gabarito congelado (linha a linha, na ordem, valor a valor)\n")
    print(f"{'arquivo':<40} {'gabar.':>7} {'export.':>7} {'iguais':>7} {'pela chave':>10} {'difer.':>6}  primeira diferença")
    c1 = caminho_1(cfg)
    for r in c1:
        primeira = ""
        if r["diferencas"]:
            i, col, p, e = r["diferencas"][0]
            primeira = f"linha {i}, {col}: gabarito {p!r}, exportado {e!r}"
            if not r["sem_explicacao"]:
                primeira = f"explicada ({'; '.join(r['motivos'])}). " + primeira
        chave = "-" if r["iguais_pela_chave"] is None else f"{r['iguais_pela_chave']:,}"
        print(f"{r['arquivo']:<40} {r['publicado']:>7,} {r['exportado']:>7,} {r['iguais']:>7,} {chave:>10} "
              f"{len(r['diferencas']):>6}  {primeira[:150]}")
    print(f"\nArquivos iguais: {sum(1 for r in c1 if not r['diferencas'])} de {len(c1)}; "
          f"linhas iguais: {sum(r['iguais'] for r in c1):,} de {sum(r['publicado'] for r in c1):,}; "
          f"diferenças sem explicação: {sum(len(r['sem_explicacao']) for r in c1)}")

    print("\nCaminho 2: gabaritos fixos por SQL próprio sobre a silver\n")
    c2 = caminho_2(cfg)
    print(f"{'gabarito':<32} {'esperado':>14} {'SQL próprio':>14} {'gold':>14}")
    for nome, e, p, g, ok in c2:
        print(f"{nome:<32} {e!s:>14} {p!s:>14} {g!s:>14}  {'✅' if ok else '❌'}")
    print(f"\nGabaritos: {sum(1 for l in c2 if l[4])} de {len(c2)}")

    falhas = sum(len(r["sem_explicacao"]) for r in c1) + sum(1 for l in c2 if not l[4])
    print(f"\n{'Conferência OK' if not falhas else f'Conferência com {falhas} problema(s) sem explicação'}")
    return 1 if falhas else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Confere a exportação com o gabarito congelado e os gabaritos fixos.")
    parser.add_argument("--config", help="caminho do config.yaml (padrão: config.yaml da raiz)")
    args = parser.parse_args(argv)
    return conferir(carregar_config(args.config))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
