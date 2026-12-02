# Comandos da rodada 2

Rodar no terminal do seu PC, na raiz do repositório AgentAI, branch `pesquisa`, com o servidor
do LM Studio ligado. Antes: código e `PRE-REGISTRO.md` commitados.

## Antes de cada modelo

1. No LM Studio, carregar o modelo em **Q4_K_M** com os parâmetros anotados na seção 2 do
   pré-registro (contexto, slots, GPU, flash attention).
2. Nas configurações do modelo, **desligar a seed aleatória**.
3. Teste rápido (3 perguntas, saída fora dos diretórios oficiais):

```bash
python scripts/coletar_avaliacao.py --prompt v2 --recuperador palavra-chave --modelo <ID> --quant Q4_K_M --limite 3 --saida tmp/teste.csv
```

## Coletas (trocar `<ID>` pelo id que aparece no LM Studio)

```bash
python scripts/coletar_avaliacao.py --prompt v2 --recuperador palavra-chave --modelo <ID> --quant Q4_K_M
python scripts/coletar_avaliacao.py --prompt v2 --recuperador faiss         --modelo <ID> --quant Q4_K_M
python scripts/coletar_avaliacao.py --prompt v2 --recuperador nenhum        --modelo <ID> --quant Q4_K_M
```

IDs usados na rodada 1 (conferir no LM Studio):

| Modelo | ID |
|---|---|
| Mistral 7B Instruct v0.3 | `mistralai/mistral-7b-instruct-v0.3` |
| Qwen2.5 7B Instruct | `qwen2.5-7b-instruct-1m` |
| Llama 3.1 8B Instruct | `meta-llama-3.1-8b-instruct` |
| Gemma 2 9B Instruct | `gemma-2-9b-it` |

Cada coleta gera, em `resultados/geracao/rodada2/<recuperador>/`:
`coleta_<modelo>_exec1.csv`, `.condicao.json` e `.prompts.jsonl`.

## Se o script abortar

| Mensagem | O que fazer |
|---|---|
| Servidor indisponível | Ligar o servidor local no LM Studio |
| Modelo não está na lista / não carregado | Carregar o modelo certo |
| Quantização divergente | Baixar/carregar a versão Q4_K_M |
| Servidor respondeu com outro modelo | Descarregar os outros modelos e deixar só o pedido |
| Respostas diferiram com a mesma seed | Desligar a seed aleatória e recarregar; se persistir, seguir o item 4 da seção 4 do pré-registro |

## Depois das coletas

```bash
# 1. Planilha cega + sorteio do reteste (opção do pré-registro: A, B ou C)
python scripts/rodada2/preparar_anotacao.py --opcao A

# 2. Anotação (interface guiada pelo codebook v2)
streamlit run scripts/rodada2/anotar.py

# 3. LLM-juiz (carregar o Qwen2.5 14B Instruct no LM Studio)
python scripts/juiz_geracao.py --rodada2 --modelo <ID-do-juiz>

# 4. Prévia das métricas a qualquer momento
python scripts/rodada2/metricas.py --parcial

# 5. Reteste, 4 semanas depois do fim da anotação
streamlit run scripts/rodada2/anotar.py -- --arquivo resultados/geracao/rodada2/anotacao_r2_reteste.csv

# 6. Métricas finais
python scripts/rodada2/metricas.py
```

Não abrir durante a anotação: `_chave_r2.csv`, `juiz_r2.csv`, as coletas brutas e `metricas_r2.json`.
