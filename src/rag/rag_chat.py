"""Orquestra o RAG: pergunta -> retriever -> LLM local -> resposta fundamentada com fontes.

Reutiliza o cliente/LLM e o log de rastreabilidade já existentes em
`src.ai.local_llm_handler`. Regra de ouro: se a informação não está no contexto recuperado,
a resposta é "não encontrei" — o modelo NÃO deve inventar.
"""

from src.ai import local_llm_handler
from src.config.constants import COL_ID_DISCURSO
from src.config.settings import get_rag_config
from src.rag import retriever
from src.utils.logger import get_logger

logger = get_logger(__name__)

MSG_SEM_RESULTADO = (
    "Não encontrei nada sobre isso nos discursos indexados. "
    "Verifique se os discursos do período foram coletados e indexados."
)


def _montar_prompt(contexto: str, pergunta: str) -> str:
    """Prompt do chat RAG com as mesmas regras de resposta do prompt v2 da avaliação.

    Diferença declarada em relação à avaliação: aqui as fontes são trechos do texto dos
    discursos recuperados no índice FAISS completo, e não há bloco de estatísticas globais.
    """
    # f-string direta (não .format) para não colidir com eventuais chaves no contexto.
    regras = local_llm_handler.REGRAS_RESPOSTA_V2.replace(
        "nas fontes ou nas estatísticas globais acima", "nas fontes acima").replace(
        "- Não atribua contagens das estatísticas globais a um tema ou assunto específico.\n", "")
    return f"""Você é um assistente que responde perguntas sobre pronunciamentos de senadores do Senado Federal, usando somente as informações fornecidas abaixo.

Fontes recuperadas para esta pergunta (cada trecho tem um id 'ref' único):
---
{contexto}
---

Pergunta do usuário:
"{pergunta}"

{regras}

Resposta:
"""


def responder(pergunta: str, k: int | None = None) -> dict:
    """Responde à `pergunta` via RAG. Retorna `{"resposta": str, "fontes": list[dict]}`."""
    k = k or get_rag_config()["top_k"]
    contexto, fontes = retriever.recuperar(pergunta, k)

    if not fontes:
        return {"resposta": MSG_SEM_RESULTADO, "fontes": []}

    prompt = _montar_prompt(contexto, pergunta)
    try:
        resp = local_llm_handler.client.chat.completions.create(
            model=local_llm_handler._CFG["model"],
            messages=[{"role": "user", "content": prompt}],
            temperature=local_llm_handler.TEMPERATURA_APP,
            max_tokens=local_llm_handler.MAX_TOKENS_APP,
        )
        resposta = resp.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Erro ao gerar resposta RAG: {e}", exc_info=True)
        return {
            "resposta": "Desculpe, tive uma dificuldade momentânea ao gerar a resposta. "
                        "Verifique se o LM Studio está servindo o modelo e tente novamente.",
            "fontes": fontes,
        }

    # Rastreabilidade: reaproveita o trace do chat (origem própria para segmentar keyword x RAG).
    refs = [f["ref"] for f in fontes]
    codigos = [str(f.get(COL_ID_DISCURSO, "")) for f in fontes]
    local_llm_handler._registrar_trace(
        pergunta, refs, resposta, origem="discurso_rag", fontes_codigos=codigos
    )
    return {"resposta": resposta, "fontes": fontes}
