"""Monta a planilha de anotação CEGA da rodada 2 e sorteia o reteste (antes da anotação).

Lê as coletas `resultados/geracao/rodada2/<recuperador>/coleta_<modelo>_exec1.csv` e os
`.prompts.jsonl` (para a tabela de fontes de cada resposta). Gera em `rodada2/`:

- `anotacao_r2.csv`          planilha cega (embaralhada, semente 4242, sem modelo/condição);
- `anotacao_r2_reteste.csv`  30% das linhas, estratificado por tipo × condição (semente 2027),
                             em outra ordem e em branco; anotar 4 semanas depois;
- `_chave_r2.csv`            anotacao_id -> modelo, recuperador, execução (NÃO abrir).

Opções do pré-registro (seção 3):
  A: Mistral nas 3 condições + demais modelos em FAISS (padrão)
  B: todas as coletas
  C: FAISS e sem recuperação, todos os modelos

Uso:
    python scripts/rodada2/preparar_anotacao.py --opcao A
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from src.eval.carregar_geracao import carregar_coleta_r2

GDIR = ROOT / "resultados" / "geracao"
R2 = GDIR / "rodada2"
RECUPERADORES = ["palavra-chave", "faiss", "nenhum"]
SEMENTE_ORDEM, SEMENTE_RETESTE, FRACAO_RETESTE = 4242, 2027, 0.30
CAMPOS = ["anotacao_id", "pergunta_id", "tipo", "tem_resposta_no_corpus", "pergunta",
          "gold_nota", "gold_evidencia", "resposta_gerada", "refs_citados", "fontes",
          "suporte_gold", "erro_secundario", "citacoes", "erro_atribuicao",
          "afirmacao_sem_citacao", "recusa_correta", "pt_formal", "completude", "observacao"]


def _norm(v: str) -> str:
    s = str(v).strip().lower()
    return {"nao": "Não", "não": "Não", "sim": "Sim", "parcial": "Parcial"}.get(s, str(v).strip())


def _perguntas() -> dict[str, dict]:
    d = json.loads((GDIR / "perguntas.json").read_text(encoding="utf-8-sig"))
    ps = d.get("perguntas", d) if isinstance(d, dict) else d
    return {p["id"]: p for p in ps}


def _linha_corpus(r) -> dict:
    return {"data": str(r["Data"])[:10], "parlamentar": r["Parlamentar"], "partido": r["Partido"],
            "tema": r["Tema"], "resumo": r["Resumo"]}


def _gold(gold_ids: str, idx: pd.DataFrame) -> str:
    partes = []
    for gid in str(gold_ids or "").replace(";", ",").split(","):
        gid = gid.strip()
        if gid.isdigit() and gid in idx.index:
            r = idx.loc[gid]
            partes.append(f"[{gid}] {r['Parlamentar']} ({str(r['Data'])[:10]}, tema {r['Tema']}): {r['Resumo']}")
    return " || ".join(partes)


def _incluir(opcao: str, recuperador: str, arquivo: Path) -> bool:
    mistral = "mistral" in arquivo.name.lower()
    if opcao == "B":
        return True
    if opcao == "C":
        return recuperador in ("faiss", "nenhum")
    return mistral or recuperador == "faiss"  # A


def _tem_notas(path: Path) -> bool:
    if not path.exists():
        return False
    with path.open(encoding="utf-8-sig", newline="") as f:
        return any(str(r.get("suporte_gold", "")).strip() for r in csv.DictReader(f, delimiter=";"))


def _gravar(path: Path, linhas: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS, delimiter=";", lineterminator="\r\n")
        w.writeheader()
        w.writerows(linhas)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--opcao", choices=["A", "B", "C"], default="A")
    ap.add_argument("--force", action="store_true", help="Sobrescreve mesmo com notas preenchidas.")
    args = ap.parse_args()

    destino, reteste_path, chave_path = R2 / "anotacao_r2.csv", R2 / "anotacao_r2_reteste.csv", R2 / "_chave_r2.csv"
    if (_tem_notas(destino) or _tem_notas(reteste_path)) and not args.force:
        raise SystemExit(f"ABORTADO: já há notas em {destino.name} ou {reteste_path.name}.")

    perguntas = _perguntas()
    corpus = pd.read_csv(GDIR / "corpus_snapshot.csv")
    idx = corpus.set_index(corpus["id_discurso"].astype(str))

    registros = []
    for rec in RECUPERADORES:
        for arq in sorted((R2 / rec).glob("coleta_*_exec1.csv")):
            if not _incluir(args.opcao, rec, arq):
                continue
            prompts = {}
            pj = arq.with_suffix(".prompts.jsonl")
            if pj.exists():
                for ln in pj.read_text(encoding="utf-8").splitlines():
                    if ln.strip():
                        d = json.loads(ln)
                        prompts[d["pergunta_id"]] = d
            for r in carregar_coleta_r2(arq):
                pid = r["pergunta_id"]
                p = perguntas[pid]
                codigos = (prompts.get(pid) or {}).get("codigos_recuperados") or []
                fontes = [{"ref": f"D{i + 1}", **_linha_corpus(idx.loc[str(c)])}
                          for i, c in enumerate(codigos) if str(c) in idx.index]
                validos = {f["ref"] for f in fontes}
                citados = list(dict.fromkeys(r["ids_citados"]))
                sem = _norm(p.get("tem_resposta_no_corpus", "")) == "Não"
                registros.append({
                    "_modelo": r["modelo"], "_recuperador": rec, "_arquivo": arq.name,
                    "pergunta_id": pid, "tipo": p.get("tipo", ""),
                    "tem_resposta_no_corpus": _norm(p.get("tem_resposta_no_corpus", "")),
                    "pergunta": p.get("texto", ""), "gold_nota": p.get("obs", ""),
                    "gold_evidencia": _gold(p.get("gold_ids", ""), idx),
                    "resposta_gerada": r["resposta_gerada"],
                    "refs_citados": ",".join(citados),
                    "fontes": json.dumps(fontes, ensure_ascii=False),
                    "recusa_correta": "" if sem else "n/a",
                    "_refs_fora": ",".join(c for c in citados if c not in validos),
                })
    if not registros:
        raise SystemExit("Nenhuma coleta da rodada 2 encontrada (exec1).")

    random.Random(SEMENTE_ORDEM).shuffle(registros)
    for i, reg in enumerate(registros, 1):
        reg["anotacao_id"] = f"R{i:03d}"

    # Sorteio do reteste: 30% por estrato tipo × recuperador.
    estratos = defaultdict(list)
    for reg in registros:
        estratos[(reg["tipo"], reg["_recuperador"])].append(reg)
    rng = random.Random(SEMENTE_RETESTE)
    sorteados = []
    for chave in sorted(estratos):
        grupo = sorted(estratos[chave], key=lambda x: x["anotacao_id"])
        k = max(1, round(len(grupo) * FRACAO_RETESTE))
        sorteados += rng.sample(grupo, k)
    rng.shuffle(sorteados)

    publico = lambda reg: {c: reg.get(c, "") for c in CAMPOS}  # noqa: E731
    _gravar(destino, [publico(r) for r in registros])
    _gravar(reteste_path, [publico(r) for r in sorteados])
    with chave_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\r\n")
        w.writerow(["anotacao_id", "modelo", "recuperador", "arquivo", "pergunta_id", "refs_fora_da_tabela"])
        for r in registros:
            w.writerow([r["anotacao_id"], r["_modelo"], r["_recuperador"], r["_arquivo"], r["pergunta_id"], r["_refs_fora"]])

    print(f"Opção {args.opcao}: {len(registros)} respostas | reteste: {len(sorteados)}")
    print(f"  {destino}\n  {reteste_path}\n  {chave_path} (não abrir)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
