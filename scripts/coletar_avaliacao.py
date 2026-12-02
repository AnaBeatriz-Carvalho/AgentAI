"""CLI: roda o conjunto fixo de perguntas contra um modelo do LM Studio e gera o CSV de
coleta (formato HEADER do EvalLogger) para a avaliação comparativa de modelos.

Princípio da avaliação: fixar TUDO exceto o fator estudado (modelo, recuperador ou prompt).

Rodada 1 (jun/2026, congelada): prompt v1, recuperação por palavra-chave. As coletas de
`resultados/geracao/coleta_*.csv` nunca são sobrescritas.

Rodada 2 (pré-registrada em `resultados/geracao/rodada2/PRE-REGISTRO.md`): use
`--prompt v2`. Em relação à rodada 1, o script agora:
  - PEDE ao servidor o modelo de `--modelo` (antes pedia sempre o LOCAL_LLM_MODEL do .env;
    por isso as coletas FAISS de out/2026 saíram todas do Mistral);
  - confere, antes de começar, se o modelo está carregado e se a quantização confere com
    `--quant` (API REST do LM Studio, quando disponível);
  - confere, a cada resposta, se o modelo que respondeu é o pedido; se não for, aborta;
  - testa o determinismo (mesma pergunta duas vezes, mesma seed) e aborta se as respostas
    diferirem, o que indica a seed aleatória ligada no LM Studio;
  - define `max_tokens`;
  - aceita `--recuperador nenhum` (condição sem recuperação: o prompt vai sem fontes);
  - grava, ao lado do CSV, um JSON com a condição completa (modelo, quantização, contexto,
    seed, temperatura, max_tokens, prompt, recuperador, hashes do corpus e das perguntas,
    commit do código) e um JSONL com o prompt exato enviado em cada pergunta.

Saídas da rodada 2:
  resultados/geracao/rodada2/<recuperador>/coleta_<modelo>_exec<n>.csv
  resultados/geracao/rodada2/<recuperador>/coleta_<modelo>_exec<n>.condicao.json
  resultados/geracao/rodada2/<recuperador>/coleta_<modelo>_exec<n>.prompts.jsonl

Uso (rodada 2):
    python scripts/coletar_avaliacao.py --prompt v2 --recuperador palavra-chave \
        --modelo mistralai/mistral-7b-instruct-v0.3 --quant Q4_K_M
    python scripts/coletar_avaliacao.py --prompt v2 --recuperador faiss  --modelo <id> --quant Q4_K_M
    python scripts/coletar_avaliacao.py --prompt v2 --recuperador nenhum --modelo <id> --quant Q4_K_M

Teste rápido (3 perguntas, sem gravar nos diretórios oficiais):
    python scripts/coletar_avaliacao.py --prompt v2 --modelo <id> --quant Q4_K_M --limite 3 --saida tmp/teste.csv

NÃO preenche colunas de anotação humana: essas são anotação manual e cega.
"""

import argparse
import hashlib
import inspect
import json
import platform
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from src.ai import local_llm_handler as llm
from src.ai.local_llm_handler import gerar_resposta_qa
from src.config.constants import MAX_FONTES_PROMPT
from src.config.settings import get_env, get_local_llm_config
from src.utils.rastreabilidade import extrair_ids_citados
from src.utils.eval_logger import EvalLogger

EVAL_DIR = ROOT / "resultados" / "geracao"
RODADA2_DIR = EVAL_DIR / "rodada2"
SNAPSHOT_CSV = EVAL_DIR / "corpus_snapshot.csv"
PERGUNTAS_PADRAO = EVAL_DIR / "perguntas.json"
SUBPASTA_RODADA1 = {"palavra-chave": "recoleta_palavra_chave", "faiss": "faiss", "nenhum": "sem_recuperacao"}
MAX_TOKENS_PADRAO = 512


def _carregar_snapshot(caminho: Path) -> pd.DataFrame:
    if not caminho.exists():
        raise SystemExit(
            f"Snapshot de corpus não encontrado: {caminho}\n"
            "Use resultados/geracao/corpus_snapshot.csv (versionado)."
        )
    df = pd.read_csv(caminho)
    if "Data" in df.columns:
        df["Data"] = pd.to_datetime(df["Data"], errors="coerce")
    return df


def _carregar_perguntas(caminho: Path) -> list[dict]:
    if not caminho.exists():
        raise SystemExit(f"Arquivo de perguntas não encontrado: {caminho}")
    dados = json.loads(caminho.read_text(encoding="utf-8-sig"))
    perguntas = dados.get("perguntas", []) if isinstance(dados, dict) else dados
    norm: list[dict] = []
    for p in perguntas:
        if not isinstance(p, dict):
            continue
        pid = p.get("id")
        texto = p.get("texto") or p.get("pergunta")
        if not (pid and texto):
            continue
        norm.append({
            "id": pid,
            "texto": texto,
            "tipo": p.get("tipo", ""),
            "tem_resposta": p.get("tem_resposta_no_corpus") or p.get("tem_resposta", ""),
        })
    return norm


def _sanitizar(nome: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", nome).strip("_") or "modelo"


def _sha256_arquivo(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def _sha256_texto(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                              timeout=10).stdout.strip()
    except Exception:
        return ""


def _get_json(url: str) -> dict | None:
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None


def _info_modelo_v1(raiz: str, modelo: str) -> dict | None:
    """Procura o modelo na API REST v1 do LM Studio (>= 0.4): GET /api/v1/models.

    Casa por id de instância carregada ou por key. Devolve um resumo com estado,
    quantização e configuração de carga.
    """
    dados = _get_json(f"{raiz}/api/v1/models")
    if not dados:
        return None
    for m in dados.get("models", []):
        inst = [i for i in (m.get("loaded_instances") or []) if i.get("id") == modelo]
        if inst or m.get("key") == modelo:
            q = m.get("quantization") or {}
            return {
                "api": "v1",
                "key": m.get("key"),
                "publisher": m.get("publisher"),
                "state": "loaded" if inst or m.get("loaded_instances") else "not-loaded",
                "quantization": q.get("name") if isinstance(q, dict) else q,
                "load_config": (inst[0].get("config") if inst else None),
                "max_context_length": m.get("max_context_length"),
            }
    return {}


def _verificar_servidor(modelo: str, quant: str, forcar: bool) -> dict:
    """Confere se o modelo pedido existe e está carregado, e se a quantização confere.

    Usa a API OpenAI (/v1/models) e a API REST do LM Studio: v1 (/api/v1/models, LM Studio
    0.4+) ou, se ausente, v0 (/api/v0/models/<id>). Ambas informam estado e quantização.
    """
    base = get_local_llm_config()["base_url"].rstrip("/")
    raiz = re.sub(r"/v1$", "", base)
    info: dict = {"base_url": base}

    lista = _get_json(f"{base}/models")
    if lista is None:
        raise SystemExit(f"Servidor indisponível em {base}. Abra o LM Studio e ligue o servidor local.")
    ids = [m.get("id") for m in lista.get("data", [])]
    info["modelos_listados"] = ids
    if modelo not in ids:
        raise SystemExit(f"Modelo '{modelo}' não está na lista do servidor: {ids}")

    rest = _info_modelo_v1(raiz, modelo)
    if rest is None:
        v0 = _get_json(f"{raiz}/api/v0/models/{modelo}")
        if v0 is not None:
            rest = {"api": "v0", "state": v0.get("state"), "quantization": v0.get("quantization"),
                    "max_context_length": v0.get("max_context_length"), "bruto": v0}
    if not rest:
        info["api_rest_lmstudio"] = "indisponível"
        print("  [aviso] API REST do LM Studio indisponível: estado e quantização não conferidos.")
        if not forcar:
            raise SystemExit("Sem como conferir quantização/estado. Use --forcar para seguir mesmo assim.")
        return info

    info["api_rest_lmstudio"] = rest
    estado = rest.get("state")
    quant_srv = str(rest.get("quantization") or "")
    if estado != "loaded" and not forcar:
        raise SystemExit(f"Modelo '{modelo}' não está carregado (state={estado}). Carregue-o no LM Studio.")
    if quant and quant_srv and quant.lower() != quant_srv.lower() and not forcar:
        raise SystemExit(f"Quantização divergente: pedida {quant}, carregada {quant_srv}.")
    return info


def _fontes_para(recuperador_nome: str, recuperador, df: pd.DataFrame, texto: str):
    if recuperador_nome == "nenhum":
        return df.head(0)
    if recuperador is not None:
        return recuperador.selecionar(texto)
    return None  # palavra-chave: recuperação padrão dentro de _montar_prompt_qa


def _conferir_modelo(pedido: str, respondeu: str | None) -> None:
    if respondeu and respondeu != pedido:
        raise SystemExit(
            f"O servidor respondeu com '{respondeu}', mas foi pedido '{pedido}'. "
            "Coleta abortada para não gravar respostas com rótulo errado."
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Coleta de avaliação comparativa de modelos.")
    parser.add_argument("--modelo", type=str, default=None,
                        help="Id do modelo PEDIDO ao servidor (obrigatório na rodada 2).")
    parser.add_argument("--quant", type=str, default=None,
                        help="Quantização esperada (obrigatória na rodada 2), ex.: Q4_K_M.")
    parser.add_argument("--seed", type=str, default=None, help="Seed (default: env LLM_SEED ou 42).")
    parser.add_argument("--temperatura", type=float, default=None,
                        help="Temperatura (default: env LLM_EVAL_TEMPERATURE ou 0.1).")
    parser.add_argument("--max-tokens", type=int, default=None,
                        help=f"Limite de tokens de saída (default rodada 2: {MAX_TOKENS_PADRAO}; rodada 1: sem limite).")
    parser.add_argument("--prompt", choices=["v1", "v2"], default="v1",
                        help="Versão do prompt. v2 = rodada 2 pré-registrada.")
    parser.add_argument("--execucao", type=int, default=1,
                        help="Número da execução (para repetir a mesma condição).")
    parser.add_argument("--perguntas", type=str, default=str(PERGUNTAS_PADRAO))
    parser.add_argument("--snapshot", type=str, default=str(SNAPSHOT_CSV))
    parser.add_argument("--saida", type=str, default=None, help="CSV de saída (sobrepõe o padrão).")
    parser.add_argument("--limite", type=int, default=None, help="Roda só as N primeiras perguntas.")
    parser.add_argument("--no-stream", action="store_true",
                        help="Desliga o streaming (não mede latência até o 1º token).")
    parser.add_argument("--recuperador", choices=["palavra-chave", "faiss", "nenhum"],
                        default="palavra-chave", help="Recuperação usada para montar as fontes do prompt.")
    parser.add_argument("--embedding-model", type=str, default=None,
                        help="Modelo de embedding do FAISS (default: RAG_EMBEDDING_MODEL do .env).")
    parser.add_argument("--sem-teste-determinismo", action="store_true",
                        help="Pula o teste de determinismo (não recomendado na rodada 2).")
    parser.add_argument("--forcar", action="store_true",
                        help="Segue mesmo sem conseguir conferir estado/quantização no servidor.")
    parser.add_argument("--sobrescrever", action="store_true",
                        help="Permite sobrescrever uma coleta da rodada 2 já existente.")
    args = parser.parse_args()

    rodada2 = args.prompt == "v2"
    if rodada2 and not (args.modelo and args.quant):
        raise SystemExit("Na rodada 2 (--prompt v2), --modelo e --quant são obrigatórios.")

    temperatura = args.temperatura if args.temperatura is not None else float(get_env("LLM_EVAL_TEMPERATURE", "0.1"))
    seed_str = args.seed if args.seed is not None else str(get_env("LLM_SEED", "42"))
    try:
        seed: int | str = int(seed_str)
    except (TypeError, ValueError):
        seed = seed_str
    quant = args.quant if args.quant is not None else (get_env("LOCAL_LLM_MODEL_QUANT", "") or "")
    max_tokens = args.max_tokens if args.max_tokens is not None else (MAX_TOKENS_PADRAO if rodada2 else None)
    modelo_pedido = args.modelo or get_env("LOCAL_LLM_MODEL", "modelo")
    stream = not args.no_stream

    df = _carregar_snapshot(Path(args.snapshot))
    perguntas = _carregar_perguntas(Path(args.perguntas))
    if not perguntas:
        raise SystemExit("Nenhuma pergunta válida no arquivo de perguntas.")
    if args.limite is not None:
        perguntas = perguntas[:args.limite]

    # Caminho de saída definido antes de gastar tempo de GPU.
    if args.saida:
        saida = Path(args.saida)
    elif rodada2:
        saida = RODADA2_DIR / args.recuperador / f"coleta_{_sanitizar(modelo_pedido)}_exec{args.execucao}.csv"
    else:
        saida = EVAL_DIR / SUBPASTA_RODADA1[args.recuperador] / f"coleta_{_sanitizar(modelo_pedido)}.csv"
    congeladas = {q.resolve() for q in EVAL_DIR.glob("coleta_*.csv")}
    if saida.resolve() in congeladas:
        raise SystemExit(f"Recusado: {saida} é uma coleta congelada da rodada 1. Use outro --saida.")
    if rodada2 and not args.saida and saida.exists() and not args.sobrescrever:
        raise SystemExit(f"{saida} já existe. Use --execucao <n> para uma nova execução ou --sobrescrever.")

    print("Conferindo o servidor...")
    info_servidor = _verificar_servidor(modelo_pedido, quant, args.forcar) if rodada2 else {}

    recuperador = None
    if args.recuperador == "faiss":
        from src.eval.recuperador_denso import RecuperadorDenso
        recuperador = RecuperadorDenso(df, model_name=args.embedding_model)

    def gerar(texto: str, timer=None):
        fontes = _fontes_para(args.recuperador, recuperador, df, texto)
        return gerar_resposta_qa(df, texto, temperature=temperatura, seed=seed, timer=timer,
                                 stream=stream, fontes_usadas=fontes, modelo=modelo_pedido,
                                 max_tokens=max_tokens, versao_prompt=args.prompt)

    determinismo: dict = {"testado": False}
    if rodada2 and not args.sem_teste_determinismo:
        print("Teste de determinismo (mesma pergunta duas vezes, mesma seed)...")
        texto0 = perguntas[0]["texto"]
        r1, r2 = gerar(texto0), gerar(texto0)
        _conferir_modelo(modelo_pedido, r1.modelo)
        iguais = r1.resposta == r2.resposta
        determinismo = {"testado": True, "pergunta_id": perguntas[0]["id"], "respostas_identicas": iguais}
        if not iguais:
            raise SystemExit(
                "As duas respostas diferiram com a mesma seed. Provável causa: seed aleatória ligada\n"
                "no LM Studio (configurações do modelo). Desligue, recarregue o modelo e rode de novo.\n"
                "Se mesmo assim diferir (não determinismo da GPU), rode com --sem-teste-determinismo\n"
                "e registre isso no pré-registro."
            )
        print("  ok: respostas idênticas.")

    logger = EvalLogger(model=modelo_pedido, quant=quant, temperature=temperatura, seed=seed)
    prompts_log: list[dict] = []

    print(f"Corpus congelado: {len(df)} discursos | perguntas: {len(perguntas)}")
    print(f"Modelo: {modelo_pedido} | quant: {quant or '-'} | temp: {temperatura} | seed: {seed} | "
          f"max_tokens: {max_tokens} | prompt: {args.prompt} | recuperador: {args.recuperador}\n")

    for i, p in enumerate(perguntas, 1):
        pid, texto, tipo, tem_resposta = p["id"], p["texto"], p["tipo"], p["tem_resposta"]
        timer = logger.start()
        try:
            res = gerar(texto, timer)
            if rodada2:
                _conferir_modelo(modelo_pedido, res.modelo)
            elif not args.modelo and res.modelo:
                logger.model = res.modelo
            resposta_txt, ids_recuperados, tokens = res.resposta, res.ids_recuperados, res.tokens_gerados
            prompts_log.append({"pergunta_id": pid, "modelo_resposta": res.modelo,
                                "ids_recuperados": ids_recuperados, "codigos_recuperados": res.fontes_codigos,
                                "prompt_tokens": res.prompt_tokens,
                                "prompt_sha256": _sha256_texto(res.prompt), "prompt": res.prompt})
        except SystemExit:
            raise
        except Exception as e:  # uma falha não derruba a coleta inteira
            print(f"  [ERRO] {pid}: {e}")
            resposta_txt, ids_recuperados, tokens = f"[ERRO_GERACAO] {e}", [], None

        ids_citados = extrair_ids_citados(resposta_txt)
        logger.record(
            pergunta_id=pid, tipo=tipo, resposta=resposta_txt,
            ids_recuperados=ids_recuperados, ids_citados=ids_citados,
            corpus_ids=set(ids_recuperados), tem_resposta_no_corpus=tem_resposta,
            tokens_gerados=tokens, timer=timer,
        )
        print(f"  [{i}/{len(perguntas)}] {pid} ({tipo}) recup={len(ids_recuperados)} citados={len(ids_citados)}")

    saida.parent.mkdir(parents=True, exist_ok=True)
    # Rodada 2 grava com ';', o mesmo separador das coletas congeladas lidas por
    # src/eval/carregar_geracao.py e scripts/metricas_geracao.py.
    logger.to_csv(str(saida), delimiter=";" if rodada2 else ",")

    if rodada2:
        funcao_prompt = llm._prompt_qa_v2 if args.prompt == "v2" else llm._montar_prompt_qa
        condicao = {
            "gerado_em": datetime.now().isoformat(timespec="seconds"),
            "arquivo_coleta": saida.name,
            "execucao": args.execucao,
            "modelo_pedido": modelo_pedido,
            "quantizacao_declarada": quant,
            "servidor": info_servidor,
            "temperatura": temperatura,
            "seed": seed,
            "teste_determinismo": determinismo,
            "max_tokens": max_tokens,
            "stream": stream,
            "prompt_versao": args.prompt,
            "prompt_template_sha256": _sha256_texto(
                inspect.getsource(funcao_prompt) + (llm.REGRAS_RESPOSTA_V2 if args.prompt == "v2" else "")),
            "recuperador": args.recuperador,
            "k_fontes": MAX_FONTES_PROMPT if args.recuperador != "nenhum" else 0,
            "embedding_model": (args.embedding_model or get_env("RAG_EMBEDDING_MODEL", "")) if args.recuperador == "faiss" else None,
            "corpus": {"arquivo": str(Path(args.snapshot).name), "sha256": _sha256_arquivo(Path(args.snapshot)), "n": len(df)},
            "perguntas": {"arquivo": str(Path(args.perguntas).name), "sha256": _sha256_arquivo(Path(args.perguntas)), "n": len(perguntas)},
            "codigo": {"commit": _git("rev-parse", "HEAD"), "branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
                       "alteracoes_nao_commitadas": bool(_git("status", "--porcelain"))},
            "ambiente": {"python": platform.python_version(), "sistema": platform.platform()},
            "prompt_tokens_max": max((p["prompt_tokens"] for p in prompts_log if p.get("prompt_tokens")), default=None),
            "resumo": logger.summary(),
        }
        saida.with_suffix(".condicao.json").write_text(
            json.dumps(condicao, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        with saida.with_suffix(".prompts.jsonl").open("w", encoding="utf-8") as f:
            for linha in prompts_log:
                f.write(json.dumps(linha, ensure_ascii=False, default=str) + "\n")

    print(f"\nCSV gerado: {saida}")
    print(f"Sanity-check: {logger.summary()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
