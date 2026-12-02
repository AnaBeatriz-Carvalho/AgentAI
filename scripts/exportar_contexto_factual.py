"""Reconstrói o contexto injetado no agente em cada cenário da avaliação factual (dimensão 4.3).

O contexto é determinístico: sai do corpus SQLite (mesmo recorte de ``avaliar_factual.py``)
e de ``_montar_prompt_qa`` (estatísticas agregadas + fontes recuperadas por palavra-chave).
Este script **não chama o LLM** e **não altera** ``avaliacao_factual.csv``: só grava o
prompt exato de cada cenário em ``resultados/factual/contexto_cenarios.jsonl``.

Antes de gravar, confere que os cenários reconstruídos (tipo, pergunta e resposta esperada)
são idênticos aos do CSV versionado. Se houver divergência, o corpus local não corresponde
ao usado na avaliação e o script aborta sem gravar nada.

Uso::

    python scripts/exportar_contexto_factual.py
    python scripts/exportar_contexto_factual.py --db caminho/para/agentai.sqlite
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import avaliar_factual as af  # noqa: E402
from src.ai.local_llm_handler import _montar_prompt_qa  # noqa: E402
from src.data import db  # noqa: E402


def _conferir_com_csv(cenarios: list[dict], csv_avaliacao: Path) -> list[str]:
    """Devolve as divergências entre os cenários reconstruídos e o CSV versionado."""
    with csv_avaliacao.open(encoding="utf-8-sig", newline="") as fh:
        linhas = list(csv.DictReader(fh))
    erros = []
    if len(linhas) != len(cenarios):
        erros.append(f"nº de cenários: reconstruído {len(cenarios)}, CSV {len(linhas)}")
    for i, (cen, lin) in enumerate(zip(cenarios, linhas), start=1):
        esperado = str(cen.get("esperado_exibicao", cen.get("esperado")))
        if (str(i), cen["tipo"], cen["pergunta"], esperado) != (
                lin["id"], lin["tipo"], lin["pergunta"], lin["resposta_esperada"]):
            erros.append(f"cenário {i}: {cen['pergunta']!r} / {esperado!r} "
                         f"vs CSV {lin['pergunta']!r} / {lin['resposta_esperada']!r}")
    return erros


def main() -> int:
    ap = argparse.ArgumentParser(description="Exporta o contexto dos cenários da avaliação factual.")
    ap.add_argument("--db", default=str(db.CAMINHO_DB_PADRAO))
    ap.add_argument("--inicio", default="2026-05-01")
    ap.add_argument("--fim", default="2026-05-31")
    ap.add_argument("--csv", default=str(af.SAIDA_PADRAO),
                    help="CSV versionado da avaliação, usado só para conferência.")
    ap.add_argument("--saida", default=str(af.SAIDA_PADRAO.parent / af.NOME_CONTEXTO))
    args = ap.parse_args()

    df = af._carregar_df(args.db, args.inicio, args.fim)
    if df.empty:
        print("Nenhum discurso de senador no período. Confira --db, --inicio e --fim.")
        return 1

    cenarios = af._construir_cenarios(df)
    erros = _conferir_com_csv(cenarios, Path(args.csv))
    if erros:
        print("Cenários reconstruídos divergem do CSV versionado; nada foi gravado:")
        for e in erros:
            print("  -", e)
        return 1

    registros = []
    for i, cen in enumerate(cenarios, start=1):
        prompt, _, ids_fontes, codigos_fontes = _montar_prompt_qa(df, cen["pergunta"])
        registros.append(af.registro_contexto(i, cen, prompt, ids_fontes, codigos_fontes))

    af.gravar_contextos(Path(args.saida), registros)
    print(f"{len(registros)} cenários conferidos com {args.csv}; contexto em {args.saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
