"""Interface de anotação da rodada 2 (codebook v2). Uso local da anotadora.

Mostra um item por vez: pergunta, gold, resposta e a tabela de fontes daquela resposta.
Conduz a anotação pelas perguntas do codebook v2 (`src/eval/rubrica_v2.py`): suporte ao gold,
suporte de cada citação, erro de atribuição, afirmação sem citação, completude e português.
Grava as notas na planilha e o caminho de decisão em `<arquivo>_decisoes.csv`.
Não lê a chave dos modelos nem as notas do LLM-juiz.

Uso:
    streamlit run scripts/rodada2/anotar.py
    streamlit run scripts/rodada2/anotar.py -- --arquivo resultados/geracao/rodada2/anotacao_r2_reteste.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from src.eval import rubrica_v2 as rb  # noqa: E402

PADRAO = ROOT / "resultados" / "geracao" / "rodada2" / "anotacao_r2.csv"


def _args() -> Path:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arquivo", default=str(PADRAO))
    a, _ = ap.parse_known_args()
    p = Path(a.arquivo)
    return p if p.is_absolute() else ROOT / p


def _destacar(texto: str) -> str:
    t = (texto or "").replace("$", "\\$")
    t = re.sub(r"(?<![\w*])(\d[\d.,]*)", r"**\1**", t)
    return re.sub(r"\[(D\d+)\]", r"`[\1]`", t)


def _ler_decisoes(path: Path) -> dict[str, dict]:
    p = rb.caminho_decisoes(path)
    if not p.exists():
        return {}
    with open(p, encoding="utf-8-sig", newline="") as f:
        return {r["anotacao_id"]: r for r in csv.DictReader(f, delimiter=";")}


def _salvar_decisoes(path: Path, decisoes: dict[str, dict]) -> None:
    with open(rb.caminho_decisoes(path), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rb.CAMPOS_DECISAO, delimiter=";", lineterminator="\r\n")
        w.writeheader()
        for aid in sorted(decisoes):
            w.writerow({c: decisoes[aid].get(c, "") for c in rb.CAMPOS_DECISAO})


def _pendente(linhas) -> int:
    for i, r in enumerate(linhas):
        if not rb.anotada(r):
            return i
    return 0


def main() -> None:
    st.set_page_config(page_title="Anotação rodada 2", layout="wide")
    arquivo = _args()
    if not arquivo.exists():
        st.error(f"Arquivo não encontrado: {arquivo}")
        return
    campos, linhas, term = rb.ler_planilha(arquivo)
    decisoes = _ler_decisoes(arquivo)
    n = len(linhas)
    feitas = sum(rb.anotada(r) for r in linhas)
    if "i" not in st.session_state:
        st.session_state.i = _pendente(linhas)
    i = st.session_state.i
    r = linhas[i]
    aid = r["anotacao_id"]
    dec = decisoes.get(aid, {})
    sem = rb.sem_resposta(r["tem_resposta_no_corpus"])
    fontes = json.loads(r.get("fontes") or "[]")
    refs = rb.refs_citados(r)
    por_ref = {f["ref"]: f for f in fontes}

    with st.sidebar:
        st.markdown(f"**Arquivo:** `{arquivo.name}`")
        st.progress(feitas / n if n else 0.0, text=f"{feitas} de {n} anotadas")
        ir = st.number_input("Ir para o item nº", 1, n, i + 1)
        c1, c2 = st.columns(2)
        if c1.button("Ir"):
            st.session_state.i = int(ir) - 1
            st.rerun()
        if c2.button("Próximo pendente"):
            st.session_state.i = _pendente(linhas)
            st.rerun()
        st.divider()
        st.markdown(
            "**Lembretes do codebook v2**\n\n"
            "- Suporte ao gold: compare com o **gold**.\n"
            "- Ponto principal = o que a pergunta pede. Afirmação falsa do mesmo tipo "
            "(outro autor, outra contagem) é erro no ponto principal.\n"
            "- Citação: compare a frase com a **linha do ref**, não com o gold.\n"
            "- Nada de regra nova: dúvida vai para a observação."
        )

    st.markdown(f"### Item {aid} · {i + 1} de {n} · {r['tipo']}" + (" · **sem resposta no corpus**" if sem else ""))
    st.markdown(f"#### {r['pergunta']}")
    cg, cr = st.columns(2)
    with cg:
        st.markdown("##### Gold")
        if r.get("gold_nota"):
            st.info(_destacar(r["gold_nota"]))
        for parte in (r.get("gold_evidencia") or "").split(" || "):
            if parte.strip():
                st.markdown("> " + _destacar(parte))
    with cr:
        st.markdown("##### Resposta")
        st.markdown(_destacar(r["resposta_gerada"]))
    with st.expander(f"Tabela de fontes desta resposta ({len(fontes)} linhas)", expanded=bool(refs)):
        if fontes:
            st.dataframe(pd.DataFrame(fontes), hide_index=True, use_container_width=True)
        else:
            st.caption("Sem fontes (condição sem recuperação).")

    st.divider()

    def radio(chave, bloco, salvo):
        ops = list(bloco["opcoes"].keys())
        idx = ops.index(salvo) if salvo in ops else None
        return st.radio(bloco["pergunta"], ops, index=idx, key=f"{chave}_{aid}",
                        format_func=lambda k: bloco["opcoes"][k])

    def inteiro(v):
        try:
            return int(v)
        except (TypeError, ValueError):
            return None

    q1, q2, q3 = st.columns(3)
    with q1:
        st.markdown("**1. Suporte ao gold**")
        acerto = radio("a", rb.pergunta_acerto(r["tem_resposta_no_corpus"]), dec.get("acerto"))
        erro = radio("b", rb.ERRO, dec.get("erro"))
        correto = radio("c", rb.PONTO_CORRETO, dec.get("ponto_correto")) if erro == "principal" else None
        d = rb.derivar(r["tem_resposta_no_corpus"], acerto, erro, correto)
        if d.aviso:
            st.warning(d.aviso)
        else:
            st.success(f"Suporte derivado: **{d.suporte}**" + (f" · recusa: **{d.recusa}**" if sem else ""))
        ajustar = st.checkbox("A nota derivada não reflete meu julgamento",
                              value=dec.get("ajuste_manual") == "sim", key=f"aj_{aid}")
        nota, just = d.suporte, ""
        if ajustar:
            nota = st.selectbox("Nota que eu atribuo", [1, 2, 3, 4], key=f"nf_{aid}",
                                index=[1, 2, 3, 4].index(inteiro(dec.get("suporte_final")) or 3))
            just = st.text_input("Por quê? (obrigatório)", value=dec.get("justificativa_ajuste", ""), key=f"js_{aid}")
    with q2:
        st.markdown("**2. Suporte da citação**")
        salvas = rb.ler_citacoes(r)
        cit: dict[str, str | None] = {}
        if not refs:
            st.caption("A resposta não cita nenhum ref.")
        for ref in refs:
            f = por_ref.get(ref)
            st.markdown(f"`[{ref}]` " + (f"{f['parlamentar']} ({f['data']}, {f['tema']}): {f['resumo']}"
                                         if f else "**fora da tabela de fontes**"))
            ops = list(rb.CITACAO)
            cit[ref] = st.radio(f"Frase(s) com [{ref}]", ops, horizontal=True, key=f"cit_{ref}_{aid}",
                                index=ops.index(salvas[ref]) if salvas.get(ref) in ops else None,
                                format_func=lambda k: rb.CITACAO[k].split(":")[0])
        atrib = radio("atr", rb.ERRO_ATRIBUICAO, r.get("erro_atribuicao")) if refs else "0"
        semcit = radio("sc", rb.SEM_CITACAO, r.get("afirmacao_sem_citacao"))
    with q3:
        st.markdown("**3. Completude**")
        comp = radio("comp", rb.COMPLETUDE, inteiro(r.get("completude")))
        st.markdown("**4. Português formal**")
        pt = radio("pt", rb.PT_FORMAL, inteiro(r.get("pt_formal")))
        obs = st.text_area("Observação", value=r.get("observacao", ""), key=f"obs_{aid}")

    pode = (nota is not None and comp is not None and pt is not None and semcit is not None
            and atrib is not None and all(v is not None for v in cit.values())
            and (not ajustar or just.strip()))
    b1, b2, b3 = st.columns([1, 1, 3])
    if b1.button("← Anterior", disabled=i == 0):
        st.session_state.i = i - 1
        st.rerun()
    if b2.button("Salvar e próximo →", type="primary", disabled=not pode):
        r.update({
            "suporte_gold": str(nota), "erro_secundario": d.erro_secundario,
            "citacoes": json.dumps(cit, ensure_ascii=False) if refs else "",
            "erro_atribuicao": atrib if refs else "n/a", "afirmacao_sem_citacao": semcit,
            "recusa_correta": d.recusa if sem else "n/a", "pt_formal": str(pt),
            "completude": str(comp), "observacao": obs.strip(),
        })
        linhas[i] = r
        rb.salvar_planilha(arquivo, campos, linhas, term)
        decisoes[aid] = {
            "anotacao_id": aid, "acerto": acerto, "erro": erro, "ponto_correto": correto or "",
            "suporte_derivado": d.suporte if d.suporte is not None else "", "suporte_final": nota,
            "ajuste_manual": "sim" if ajustar else "nao", "justificativa_ajuste": just.strip(),
            "salvo_em": datetime.now().isoformat(timespec="seconds"),
        }
        _salvar_decisoes(arquivo, decisoes)
        st.session_state.i = min(i + 1, n - 1)
        st.rerun()
    if not pode:
        b3.caption("Responda a todas as perguntas (e justifique se ajustou a nota) para salvar.")
    elif rb.anotada(r):
        b3.caption("Item já anotado. Salvar de novo substitui as notas.")


if __name__ == "__main__":
    main()
