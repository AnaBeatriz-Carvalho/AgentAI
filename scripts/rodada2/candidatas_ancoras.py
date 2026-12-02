"""Sorteia respostas da rodada 1 como CANDIDATAS a âncora do codebook v2.

Não lê notas humanas nem do juiz e não mostra o modelo: a anotadora julga cada candidata e
escolhe as âncoras. Exclui Q04 e Q11 (casos centrais). Para cada candidata mostra pergunta,
gold (ids e resumos), resposta e as linhas das fontes citadas (recuperação por palavra-chave
da rodada 1, reconstruída sobre o corpus congelado).

Uso: python scripts/rodada2/candidatas_ancoras.py
"""
import csv
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import pandas as pd
from src.ai.local_llm_handler import _montar_prompt_qa
from src.eval.carregar_geracao import carregar_coletas

G = ROOT / "resultados" / "geracao"
SAIDA = G / "rodada2" / "candidatas_ancoras.md"
EXCLUIR = {"Q04", "Q11"}
SEMENTE = 4242
POR_TIPO = 3

df = pd.read_csv(G / "corpus_snapshot.csv", parse_dates=["Data"])
por_id = df.set_index(df["id_discurso"].astype(str))
qs = json.loads((G / "perguntas.json").read_text(encoding="utf-8-sig"))
qs = {q["id"]: q for q in (qs["perguntas"] if isinstance(qs, dict) else qs)}

respostas = []
for r in carregar_coletas(G):
    if r["pergunta_id"] not in EXCLUIR:
        respostas.append(r)

rng = random.Random(SEMENTE)
por_tipo: dict[str, list] = {}
for r in respostas:
    por_tipo.setdefault(r["tipo"], []).append(r)
escolhidas = []
for tipo in sorted(por_tipo):
    grupo = por_tipo[tipo][:]
    rng.shuffle(grupo)
    vistos = set()
    for r in grupo:
        if r["pergunta_id"] in vistos:
            continue
        vistos.add(r["pergunta_id"])
        escolhidas.append(r)
        if len(vistos) == POR_TIPO:
            break

def linha(row) -> str:
    return f"{row['Data'].date()} | {row['Parlamentar']} ({row['Partido']}) | {row['Tema']} | {row['Resumo']}"

out = ["# Candidatas a âncora (rodada 1, sem notas e sem modelo)", "",
       f"Sorteio estratificado por tipo de pergunta, {POR_TIPO} por tipo, semente {SEMENTE}, sem Q04 e Q11.",
       "Julgue cada uma pelo codebook v2 e escolha as âncoras. O modelo foi omitido de propósito.", ""]
for n, r in enumerate(escolhidas, 1):
    q = qs[r["pergunta_id"]]
    _, fontes, ids, _ = _montar_prompt_qa(df, q["texto"])
    citados = sorted(set(re.findall(r"\[(D\d+)\]", r["resposta_gerada"])), key=lambda x: int(x[1:]))
    out += [f"## C{n:02d}. {r['pergunta_id']} ({r['tipo']}, resposta no corpus: {q.get('tem_resposta_no_corpus')})", "",
            f"**Pergunta:** {q['texto']}", "",
            f"**Gold:** ids `{q.get('gold_ids') or '-'}`; observação: {q.get('obs') or '-'}"]
    for gid in str(q.get("gold_ids") or "").replace(";", ",").split(","):
        gid = gid.strip()
        if gid and gid in por_id.index:
            out.append(f"- {gid}: {linha(por_id.loc[gid])}")
    out += ["", "**Resposta:**", "", "> " + r["resposta_gerada"].replace("\n", "\n> "), ""]
    if citados:
        out.append("**Fontes citadas (linha do ref na tabela daquela consulta):**")
        mapa = dict(zip(ids, range(len(ids))))
        for ref in citados:
            if ref in mapa:
                out.append(f"- [{ref}] {linha(fontes.iloc[mapa[ref]])}")
            else:
                out.append(f"- [{ref}] (fora da tabela recuperada)")
        out.append("")
    out += ["**Sua leitura:** suporte ao gold `__` | caminho A/B/C `__` | citações `__` | âncora de quê? `__`", "", "---", ""]

SAIDA.write_text("\n".join(out).replace("\n", "\r\n"), encoding="utf-8", newline="")
print(f"{len(escolhidas)} candidatas em {SAIDA}")
