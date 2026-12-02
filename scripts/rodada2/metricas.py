"""Métricas da rodada 2, conforme a seção 7 do PRE-REGISTRO.md.

Automáticas (todas as coletas exec1): integridade e alucinação referencial, cobertura de
citação (geral e por tipo de pergunta), tokens/s e latência (medianas).
Humanas (planilha anotada + chave): suporte ao gold (média, distribuição, proporção >= 3),
recusa correta, completude, português, erro secundário, suporte da citação, erro de
atribuição, afirmação sem citação, taxa de ajustes manuais.
Confiabilidade: reteste intra-anotador e, se existir, concordância humano x juiz.
Incerteza: IC 95% por bootstrap das diferenças pareadas por pergunta (2.000 reamostragens,
semente 2027) nos pares definidos no pré-registro.

Uso:
    python scripts/rodada2/metricas.py            # exige anotação completa
    python scripts/rodada2/metricas.py --parcial  # prévia com o que já foi anotado
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.metricas_geracao import concordancia, kappa  # noqa: E402
from src.eval import rubrica_v2 as rb  # noqa: E402
from src.eval.carregar_geracao import carregar_coleta_r2  # noqa: E402

R2 = ROOT / "resultados" / "geracao" / "rodada2"
RECUPERADORES = ["palavra-chave", "faiss", "nenhum"]
N_BOOT, SEMENTE_BOOT = 2000, 2027


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _ler(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def _cond(modelo: str, rec: str) -> str:
    return f"{modelo} | {rec}"


def automaticas() -> dict:
    out = {}
    for rec in RECUPERADORES:
        for arq in sorted((R2 / rec).glob("coleta_*_exec1.csv")):
            linhas = carregar_coleta_r2(arq)
            if not linhas:
                continue
            modelo = linhas[0]["modelo"]
            cit = sum(int(_f(r["total_citacoes"]) or 0) for r in linhas)
            val = sum(int(_f(r["citacoes_validas"]) or 0) for r in linhas)
            por_tipo = defaultdict(lambda: [0, 0])
            for r in linhas:
                por_tipo[r["tipo"]][1] += 1
                por_tipo[r["tipo"]][0] += int((_f(r["citacoes_validas"]) or 0) > 0)
            tps = [x for x in (_f(r["tokens_por_s"]) for r in linhas) if x is not None]
            lat = [x for x in (_f(r["latencia_1tok_s"]) for r in linhas) if x is not None]
            out[_cond(modelo, rec)] = {
                "modelo": modelo, "recuperador": rec, "n": len(linhas),
                "integridade_referencial": round(val / cit, 4) if cit else None,
                "alucinacao_referencial": round((cit - val) / cit, 4) if cit else None,
                "cobertura_citacao": round(sum(v[0] for v in por_tipo.values()) / len(linhas), 4),
                "cobertura_citacao_por_tipo": {t: f"{a}/{b}" for t, (a, b) in sorted(por_tipo.items())},
                "tokens_por_s_mediana": round(st.median(tps), 2) if tps else None,
                "latencia_1tok_s_mediana": round(st.median(lat), 2) if lat else None,
                "erros_geracao": sum(r["resposta_gerada"].startswith("[ERRO_GERACAO]") for r in linhas),
            }
    return out


def humanas(anot: list[dict], chave: dict[str, dict], decisoes: dict[str, dict]) -> dict:
    grupos = defaultdict(list)
    for r in anot:
        if rb.anotada(r) and r["anotacao_id"] in chave:
            k = chave[r["anotacao_id"]]
            grupos[_cond(k["modelo"], k["recuperador"])].append(r)
    out = {}
    for cond, rs in sorted(grupos.items()):
        sup = [int(r["suporte_gold"]) for r in rs]
        rec = [r["recusa_correta"] for r in rs if r["recusa_correta"] in ("0", "1")]
        cits = Counter(v for r in rs for v in rb.ler_citacoes(r).values())
        com_ref = [r for r in rs if rb.refs_citados(r)]
        out[cond] = {
            "n_anotadas": len(rs),
            "suporte_gold_media": round(st.mean(sup), 2),
            "suporte_gold_dist": {str(k): sup.count(k) for k in (1, 2, 3, 4)},
            "prop_suporte_ge3": round(sum(s >= 3 for s in sup) / len(sup), 4),
            "recusa_correta": f"{rec.count('1')}/{len(rec)}",
            "completude_media": round(st.mean(int(r["completude"]) for r in rs), 2),
            "pt_formal_media": round(st.mean(int(r["pt_formal"]) for r in rs), 2),
            "n_erro_secundario": sum(r.get("erro_secundario") == "1" for r in rs),
            "citacoes": dict(cits),
            "prop_citacoes_sustenta": round(cits["sustenta"] / sum(cits.values()), 4) if cits else None,
            "prop_respostas_erro_atribuicao": (round(sum(r["erro_atribuicao"] == "1" for r in com_ref) / len(com_ref), 4)
                                               if com_ref else None),
            "prop_afirmacao_sem_citacao": round(sum(r["afirmacao_sem_citacao"] == "1" for r in rs) / len(rs), 4),
            "ajustes_manuais": sum(decisoes.get(r["anotacao_id"], {}).get("ajuste_manual") == "sim" for r in rs),
        }
    return out


def reteste(anot: list[dict], ret: list[dict]) -> dict:
    a = {r["anotacao_id"]: r for r in anot if rb.anotada(r)}
    pares = [(a[r["anotacao_id"]], r) for r in ret if rb.anotada(r) and r["anotacao_id"] in a]
    if not pares:
        return {"n": 0}
    sup = concordancia([int(x["suporte_gold"]) for x, _ in pares], [int(y["suporte_gold"]) for _, y in pares])
    rec = [(x["recusa_correta"], y["recusa_correta"]) for x, y in pares if x["recusa_correta"] in ("0", "1")]
    cit = [(cx, rb.ler_citacoes(y).get(ref)) for x, y in pares for ref, cx in rb.ler_citacoes(x).items()]
    cit = [(p, q) for p, q in cit if q]
    return {
        "n": len(pares),
        "suporte_gold": sup,
        "recusa": {"n": len(rec), "kappa": kappa([p for p, _ in rec], [q for _, q in rec], categorias=["0", "1"])},
        "citacao": {"n": len(cit), "concordancia": round(sum(p == q for p, q in cit) / len(cit), 4) if cit else None,
                    "kappa": kappa([p for p, _ in cit], [q for _, q in cit], categorias=list(rb.CITACAO))},
    }


def juiz(anot: list[dict]) -> dict:
    notas = {r["anotacao_id"]: _f(r.get("suporte_juiz")) for r in _ler(R2 / "juiz_r2.csv")}
    pares = [(int(r["suporte_gold"]), int(notas[r["anotacao_id"]])) for r in anot
             if rb.anotada(r) and notas.get(r["anotacao_id"])]
    if not pares:
        return {"n": 0}
    return concordancia([a for a, _ in pares], [b for _, b in pares])


def bootstrap(anot: list[dict], chave: dict[str, dict], pares: list[tuple[str, str]]) -> dict:
    por = defaultdict(dict)
    for r in anot:
        if rb.anotada(r) and r["anotacao_id"] in chave:
            k = chave[r["anotacao_id"]]
            por[_cond(k["modelo"], k["recuperador"])][r["pergunta_id"]] = int(r["suporte_gold"])
    rng = random.Random(SEMENTE_BOOT)
    out = {}
    for c1, c2 in pares:
        comuns = sorted(set(por.get(c1, {})) & set(por.get(c2, {})))
        if len(comuns) < 5:
            continue
        dif = [por[c1][q] - por[c2][q] for q in comuns]
        boots = sorted(st.mean(rng.choice(dif) for _ in dif) for _ in range(N_BOOT))
        out[f"{c1}  menos  {c2}"] = {"n_perguntas": len(comuns), "diferenca_media": round(st.mean(dif), 3),
                                     "ic95": [round(boots[int(0.025 * N_BOOT)], 3), round(boots[int(0.975 * N_BOOT) - 1], 3)]}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parcial", action="store_true")
    args = ap.parse_args()

    anot = _ler(R2 / "anotacao_r2.csv")
    ret = _ler(R2 / "anotacao_r2_reteste.csv")
    chave = {r["anotacao_id"]: r for r in _ler(R2 / "_chave_r2.csv")}
    decisoes = {r["anotacao_id"]: r for r in _ler(R2 / "anotacao_r2_decisoes.csv")}
    feitas = sum(rb.anotada(r) for r in anot)
    if anot and feitas < len(anot) and not args.parcial:
        raise SystemExit(f"Anotação incompleta ({feitas}/{len(anot)}). Use --parcial para prévia.")

    auto = automaticas()
    mistral = sorted({v["modelo"] for v in auto.values() if "mistral" in v["modelo"].lower()})
    pares = []
    if mistral:
        m = mistral[0]
        pares += [(_cond(m, "palavra-chave"), _cond(m, "nenhum")), (_cond(m, "faiss"), _cond(m, "nenhum")),
                  (_cond(m, "faiss"), _cond(m, "palavra-chave"))]
        for mod in sorted({v["modelo"] for v in auto.values()} - {m}):
            pares.append((_cond(mod, "faiss"), _cond(m, "faiss")))

    rel = {
        "anotacao": {"feitas": feitas, "total": len(anot), "parcial": feitas < len(anot)},
        "automaticas": auto,
        "humanas": humanas(anot, chave, decisoes),
        "reteste_intra_anotador": reteste(anot, ret),
        "bootstrap_diferencas_suporte_gold": bootstrap(anot, chave, pares),
        "humano_x_juiz": juiz(anot),
    }
    saida = R2 / "metricas_r2.json"
    saida.write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Gravado em {saida} (anotadas: {feitas}/{len(anot)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
