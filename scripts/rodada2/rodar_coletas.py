"""Roda todas as coletas da rodada 2 em sequência, carregando cada modelo no LM Studio.

Para cada modelo: descarrega o que estiver carregado, carrega a variante Q4_K_M com os
parâmetros do pré-registro (contexto 8.192, flash attention) pela API REST v1 do LM Studio,
roda `coletar_avaliacao.py --prompt v2` nas 3 condições e descarrega o modelo. A configuração
de carga devolvida pelo LM Studio vai para `rodada2/cargas_lmstudio.jsonl`.

Coletas que já existem são puladas (rodar de novo retoma de onde parou).

Uso (no PC, com o servidor do LM Studio ligado):
    python scripts/rodada2/rodar_coletas.py
    python scripts/rodada2/rodar_coletas.py --modelos mistral qwen   # só alguns
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config.settings import get_local_llm_config  # noqa: E402

R2 = ROOT / "resultados" / "geracao" / "rodada2"
QUANT = "Q4_K_M"
CONTEXTO = 8192
RECUPERADORES = ["palavra-chave", "faiss", "nenhum"]
# nome curto -> padrão do key no LM Studio
MODELOS = {
    "mistral": r"mistral-7b-instruct-v0\.3",
    "qwen": r"qwen2\.5-7b-instruct",
    "llama": r"llama-3\.1-8b-instruct",
    "gemma": r"gemma-2-9b-it",
}


def _raiz() -> str:
    return re.sub(r"/v1/?$", "", get_local_llm_config()["base_url"].rstrip("/"))


def _req(metodo: str, caminho: str, corpo: dict | None = None, timeout: int = 600) -> dict:
    dados = json.dumps(corpo).encode() if corpo is not None else None
    r = urllib.request.Request(_raiz() + caminho, data=dados, method=metodo,
                               headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8") or "{}")


def _modelos() -> list[dict]:
    return _req("GET", "/api/v1/models").get("models", [])


def _quant(m: dict) -> str:
    q = m.get("quantization") or {}
    return str(q.get("name") if isinstance(q, dict) else q or "")


def _descarregar_tudo() -> None:
    for m in _modelos():
        for inst in m.get("loaded_instances") or []:
            _req("POST", "/api/v1/models/unload", {"instance_id": inst["id"]})
            print(f"  descarregado: {inst['id']}")


def _escolher(padrao: str) -> dict:
    cands = [m for m in _modelos() if m.get("type") == "llm" and re.search(padrao, m.get("key", ""), re.I)]
    certos = [m for m in cands if _quant(m).upper() == QUANT]
    if not certos:
        achados = [(m.get("key"), _quant(m)) for m in cands]
        raise SystemExit(f"Nenhuma variante {QUANT} para '{padrao}'. Encontrados: {achados}")
    if len(certos) > 1:
        print(f"  [aviso] {len(certos)} variantes {QUANT}; usando {certos[0].get('key')}")
    return certos[0]


def _carregar(m: dict) -> tuple[str, dict]:
    chaves = [m["key"]]
    if "@" not in m["key"]:
        chaves.append(f"{m['key']}@{QUANT.lower()}")
    ultimo_erro = None
    for chave in chaves:
        try:
            resp = _req("POST", "/api/v1/models/load", {
                "model": chave, "context_length": CONTEXTO, "flash_attention": True,
                "echo_load_config": True})
        except Exception as e:  # tenta a forma key@quant
            ultimo_erro = e
            continue
        inst = resp.get("instance_id") or chave
        # confere a quantização da instância carregada
        for mm in _modelos():
            if any(i.get("id") == inst for i in mm.get("loaded_instances") or []):
                if _quant(mm).upper() != QUANT:
                    _req("POST", "/api/v1/models/unload", {"instance_id": inst})
                    ultimo_erro = f"carregou {_quant(mm)} em vez de {QUANT}"
                    break
                return inst, resp
        else:
            return inst, resp
    raise SystemExit(f"Não consegui carregar {m['key']} em {QUANT}: {ultimo_erro}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelos", nargs="*", default=list(MODELOS), choices=list(MODELOS))
    ap.add_argument("--recuperadores", nargs="*", default=RECUPERADORES, choices=RECUPERADORES)
    args = ap.parse_args()

    status = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    if status.strip():
        print("[aviso] Há alterações não commitadas; o JSON de condição vai registrar isso.\n" + status)

    R2.mkdir(parents=True, exist_ok=True)
    log = R2 / "cargas_lmstudio.jsonl"
    pendentes = []
    for nome in args.modelos:
        print(f"\n=== {nome} ===")
        try:
            m = _escolher(MODELOS[nome])
        except SystemExit as e:
            print(f"  [pulado] {e}")
            pendentes.append(nome)
            continue
        faltam = [r for r in args.recuperadores
                  if not any(re.search(MODELOS[nome], p.name, re.I) for p in (R2 / r).glob("coleta_*_exec1.csv"))]
        if not faltam:
            print("  coletas já existem; pulando.")
            continue
        _descarregar_tudo()
        t0 = time.time()
        inst, resp = _carregar(m)
        print(f"  carregado: {inst} ({_quant(m)}) em {time.time() - t0:.0f}s")
        with log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"em": datetime.now().isoformat(timespec="seconds"), "modelo": nome,
                                "key": m.get("key"), "publisher": m.get("publisher"),
                                "quantizacao": _quant(m), "instance_id": inst, "resposta_load": resp},
                               ensure_ascii=False) + "\n")
        for rec in faltam:
            print(f"  --- {rec} ---")
            cmd = [sys.executable, str(ROOT / "scripts" / "coletar_avaliacao.py"), "--prompt", "v2",
                   "--recuperador", rec, "--modelo", inst, "--quant", QUANT]
            r = subprocess.run(cmd, cwd=ROOT)
            if r.returncode != 0:
                print(f"\nA coleta {nome}/{rec} abortou (código {r.returncode}). Veja a mensagem acima.")
                return r.returncode
        _req("POST", "/api/v1/models/unload", {"instance_id": inst})
    if pendentes:
        print(f"\nColetas feitas, exceto: {', '.join(pendentes)} (sem variante {QUANT} disponível).")
        print("Depois de baixar, rode de novo: as coletas prontas são puladas.")
        return 2
    print("\nTodas as coletas pedidas terminaram.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
