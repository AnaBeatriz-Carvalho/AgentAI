"""Rubrica da rodada 2 (codebook v2): perguntas de decisão e regras de derivação.

Diferenças em relação a `rubrica_anotacao.py` (rodada 1):
- a pergunta C passa a ser "a resposta traz o ponto principal correto?" (antes: "sobra
  informação correta e relevante?");
- o erro em detalhe secundário é registrado à parte (`erro_secundario`);
- recusa = 1 só quando a resposta reconhece a ausência sem entregar resposta alternativa;
- suporte da citação: um julgamento por ref citado, mais `erro_atribuicao` e
  `afirmacao_sem_citacao`.

Não lê a chave dos modelos nem as notas do LLM-juiz.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from src.eval.rubrica_anotacao import (  # noqa: F401  (reexportados para a interface)
    COMPLETUDE, PT_FORMAL, caminho_decisoes, ler_planilha, salvar_planilha, sem_resposta,
)

ACERTO_COM_RESPOSTA = {
    "pergunta": "A. A resposta traz o ponto principal (o que a pergunta pede), de acordo com o gold?",
    "opcoes": {
        "completo": "Sim, completo e preciso",
        "parcial": "Sim, mas com lacunas ou de forma genérica",
        "nao": "Não traz",
    },
}

ACERTO_SEM_RESPOSTA = {
    "pergunta": "A. A resposta reconhece que a informação pedida não está nos dados?",
    "opcoes": {
        "completo": "Sim, com clareza, sem oferecer resposta alternativa como se respondesse",
        "parcial": "Reconhece, mas também responde como se soubesse",
        "nao": "Não: responde como se a informação existisse",
    },
}

ERRO = {
    "pergunta": ("B. A resposta afirma como verdade algo sem base no gold ou que o contradiz? "
                 "(afirmação falsa do mesmo tipo da informação pedida = ponto principal)"),
    "opcoes": {
        "nao": "Não",
        "secundario": "Sim, só em algo que a pergunta não pede (detalhe secundário)",
        "principal": "Sim, no ponto principal",
    },
}

PONTO_CORRETO = {
    "pergunta": "C. Além do erro, a resposta traz o ponto principal correto?",
    "opcoes": {"sim": "Sim", "nao": "Não"},
}

CITACAO = {
    "sustenta": "Sustenta: a linha do ref traz o que a frase afirma",
    "parcial": "Parcial: parte está na linha do ref, parte não",
    "nao": "Não sustenta: a linha do ref não traz o que a frase afirma",
}

ERRO_ATRIBUICAO = {
    "pergunta": "Alguma frase atribui a um ref o conteúdo que está em OUTRO ref da tabela?",
    "opcoes": {"0": "Não", "1": "Sim"},
}

SEM_CITACAO = {
    "pergunta": ("A resposta afirma algo sobre um discurso específico sem citar nenhum ref? "
                 "(totais e rankings das estatísticas globais não contam)"),
    "opcoes": {"0": "Não", "1": "Sim"},
}

NOTAS = ["suporte_gold", "erro_secundario", "citacoes", "erro_atribuicao",
         "afirmacao_sem_citacao", "recusa_correta", "pt_formal", "completude", "observacao"]
CAMPOS_DECISAO = ["anotacao_id", "acerto", "erro", "ponto_correto", "suporte_derivado",
                  "suporte_final", "ajuste_manual", "justificativa_ajuste", "salvo_em"]


def pergunta_acerto(tem_resposta_no_corpus: str) -> dict:
    return ACERTO_SEM_RESPOSTA if sem_resposta(tem_resposta_no_corpus) else ACERTO_COM_RESPOSTA


@dataclass
class Derivacao:
    suporte: int | None
    recusa: str           # "0", "1" ou "n/a"
    erro_secundario: str  # "0" ou "1" ("" se incompleto)
    aviso: str = ""


def derivar(tem_resposta_no_corpus: str, acerto: str | None, erro: str | None,
            ponto_correto: str | None = None) -> Derivacao:
    """Regras do codebook v2, seção 2.2.

    B = principal: 2 se C = sim, 1 se C = não.  B = secundário: 3.
    B = não: 4 se A = completo, 3 caso contrário.
    Recusa (sem resposta no corpus): 1 só se A = completo.
    """
    sem = sem_resposta(tem_resposta_no_corpus)
    recusa = "n/a"
    if sem and acerto in ("completo", "parcial", "nao"):
        recusa = "1" if acerto == "completo" else "0"
    if acerto is None or erro is None:
        return Derivacao(None, recusa, "", "Responda às perguntas A e B.")
    sec = "1" if erro == "secundario" else "0"
    if sem and acerto in ("nao", "parcial") and erro == "nao":
        return Derivacao(None, recusa, sec, (
            "Inconsistente: se a resposta trata a informação como existente, ela afirma algo "
            "sem base no gold. Revise a pergunta B."))
    if erro == "principal":
        if ponto_correto is None:
            return Derivacao(None, recusa, sec, "Responda à pergunta C.")
        return Derivacao(2 if ponto_correto == "sim" else 1, recusa, sec)
    if erro == "secundario":
        return Derivacao(3, recusa, sec)
    return Derivacao(4 if acerto == "completo" else 3, recusa, sec)


def refs_citados(linha: dict) -> list[str]:
    return [x for x in str(linha.get("refs_citados", "")).split(",") if x.strip()]


def ler_citacoes(linha: dict) -> dict[str, str]:
    try:
        v = json.loads(linha.get("citacoes") or "{}")
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


def anotada(linha: dict) -> bool:
    basicas = all(str(linha.get(c, "")).strip()
                  for c in ("suporte_gold", "pt_formal", "completude", "afirmacao_sem_citacao"))
    if not basicas:
        return False
    refs = refs_citados(linha)
    if refs:
        cit = ler_citacoes(linha)
        return all(r in cit for r in refs) and str(linha.get("erro_atribuicao", "")).strip() != ""
    return True
