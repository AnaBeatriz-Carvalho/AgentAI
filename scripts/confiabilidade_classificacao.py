"""Confiabilidade intra-anotador do gabarito de classificação temática.

Compara a anotação final (primeira passada, `anotacao_discursos_categorizado.csv`) com a
reanotação cega dos mesmos 180 discursos (`anotacao_discursos_reteste.csv`).

Saída: `resultados/metricas/confiabilidade_gabarito.json` com concordância simples, kappa de
Cohen sobre as 10 categorias, concordância por categoria da primeira passada e a matriz das
mudanças (categoria na passada 1 -> categoria no reteste).

O gabarito usado nas métricas continua sendo a primeira passada; o reteste só mede
estabilidade do critério.

Uso:
    python scripts/confiabilidade_classificacao.py
"""

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.eval.categorias import CATEGORIAS
from src.eval.metricas import cohen_kappa, concordancia_simples

GAB = ROOT / "resultados" / "gabarito"
PADRAO_P1 = GAB / "anotacao_discursos_categorizado.csv"
PADRAO_P2 = GAB / "anotacao_discursos_reteste.csv"
PADRAO_SAIDA = ROOT / "resultados" / "metricas" / "confiabilidade_gabarito.json"


def _ler(caminho: Path) -> dict[str, str]:
    with caminho.open(encoding="utf-8-sig", newline="") as f:
        linhas = list(csv.DictReader(f))
    rotulos = {r["id_discurso"].strip(): (r.get("categoria") or "").strip() for r in linhas}
    vazios = [i for i, c in rotulos.items() if not c]
    if vazios:
        raise SystemExit(f"{caminho.name}: {len(vazios)} itens sem categoria.")
    invalidos = sorted({c for c in rotulos.values() if c not in CATEGORIAS})
    if invalidos:
        raise SystemExit(f"{caminho.name}: categorias fora da taxonomia: {invalidos}")
    return rotulos


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--passada1", default=str(PADRAO_P1))
    ap.add_argument("--reteste", default=str(PADRAO_P2))
    ap.add_argument("--saida", default=str(PADRAO_SAIDA))
    args = ap.parse_args()

    p1, p2 = _ler(Path(args.passada1)), _ler(Path(args.reteste))
    if set(p1) != set(p2):
        raise SystemExit(f"Ids diferentes entre as passadas: só na 1: {len(set(p1)-set(p2))}, "
                         f"só no reteste: {len(set(p2)-set(p1))}")
    ids = sorted(p1)
    a, b = [p1[i] for i in ids], [p2[i] for i in ids]

    por_categoria = {}
    for cat in CATEGORIAS:
        idx = [k for k, x in enumerate(a) if x == cat]
        if idx:
            por_categoria[cat] = {"n_passada1": len(idx),
                                  "mantidos_no_reteste": sum(1 for k in idx if b[k] == cat)}
    mudancas = Counter(f"{x} -> {y}" for x, y in zip(a, b) if x != y)

    relatorio = {
        "gerado_em": datetime.now().isoformat(timespec="seconds"),
        "arquivos": {"passada1": Path(args.passada1).name, "reteste": Path(args.reteste).name},
        "n": len(ids),
        "concordancia_simples": round(concordancia_simples(a, b), 4),
        "kappa_cohen": round(cohen_kappa(a, b, CATEGORIAS), 4),
        "n_divergentes": sum(1 for x, y in zip(a, b) if x != y),
        "por_categoria_passada1": por_categoria,
        "mudancas": dict(mudancas.most_common()),
        "nota": "Intra-anotador (mesma anotadora, duas passadas). Não é concordância interanotador.",
    }
    saida = Path(args.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"n={relatorio['n']} | concordância={relatorio['concordancia_simples']} | "
          f"kappa={relatorio['kappa_cohen']} | divergentes={relatorio['n_divergentes']}")
    print(f"Gravado em {saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
