# Análise de Atividades do Senado com LLM local: artefato e materiais de avaliação

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![Streamlit](https://img.shields.io/badge/Framework-Streamlit-red)

Este repositório reúne o material de reprodutibilidade de um artigo científico em avaliação. Ele contém dois blocos. O primeiro é um artefato de software que acessa dados legislativos abertos do Senado Federal (pronunciamentos e votações) por uma interface local. O segundo é o conjunto de dados, scripts e resultados que sustentam as duas frentes de avaliação reportadas no artigo: a classificação temática de discursos e a geração de respostas por quatro modelos de linguagem (LLMs) locais. Verificações complementares do ETL, da qualidade factual e da rastreabilidade de citações também estão versionadas.

Todo o processamento com LLM roda de forma local, por um servidor compatível com a API OpenAI (por exemplo, LM Studio). Não há dependência de serviços pagos ou de nuvem.

Espelho anônimo para revisão: https://anonymous.4open.science/r/repoAnon-53C0/

---

## Conteúdo do repositório

- **Artefato:** aplicação em Streamlit que coleta discursos e votações da API de Dados Abertos do Senado, classifica temas, responde a perguntas em linguagem natural e cita as fontes usadas em cada resposta.
- **Materiais de avaliação:** corpus anotado (gabarito), scripts que produzem cada métrica e os resultados versionados em `resultados/`.

Os dados do Senado são públicos. Os nomes de parlamentares que aparecem no corpus e nos resultados são dados públicos, não identificam a autoria da pesquisa.

---

## Reprodução dos resultados

Os resultados versionados ficam em `resultados/`, organizados por dimensão avaliada. O corpus bruto (SQLite) fica fora do versionamento (ver *Dados*) e é regenerável pela coleta a partir da API pública.

### Dados

- **Corpus de discursos:** banco SQLite local, gerado por `scripts/coletar_corpus.py`. Fica fora do versionamento (`data/*.sqlite` no `.gitignore`) por tamanho e por ser regenerável. Reproduza-o antes das avaliações que dependem do corpus.
- **Gabarito de classificação:** `resultados/gabarito/anotacao_discursos.csv` (amostra estratificada para anotação) e `resultados/gabarito/anotacao_discursos_categorizado.csv` (rótulo humano por categoria). O manifesto `resultados/gabarito/anotacao_discursos.manifesto.json` registra a semente (42), o tamanho da amostra (180, sendo 18 por categoria em 10 categorias), a população elegível e o período do corpus, para amostragem reprodutível.

### Dimensão 1: verificação do ETL (4.1)

- **Script:** `scripts/verificar_etl.py`.
- **Módulos de apoio:** `src/data/db.py`, `src/data/data_processing.py`.
- **Saída versionada:** `resultados/etl/verificacao_etl.json` (completude dos campos essenciais, consistência de duplicatas, datas, UFs e vínculos, e reprodutibilidade da re-coleta).

### Dimensão 2: classificação temática (4.2)

Ordem de execução:

1. `scripts/coletar_corpus.py` materializa o corpus no SQLite.
2. `scripts/exportar_anotacao.py` gera a amostra estratificada para anotação (semente fixa e manifesto).
3. `scripts/classificar_llm.py` classifica os discursos do gabarito com cada LLM (persistência por modelo, para comparar vários modelos).
4. `scripts/metricas_classificacao.py` calcula, contra o rótulo humano, acurácia, precisão, revocação e F1 por categoria, macro-F1, weighted-F1, Kappa de Cohen, matriz de confusão e concordância entre modelos.

- **Módulos de apoio:** `src/eval/categorias.py` (categorias e baseline por palavra-chave), `src/eval/classificador_llm.py` (prompt few-shot), `src/eval/metricas.py` (cálculo das métricas).
- **Saídas versionadas** em `resultados/metricas/`: `comparativo_modelos.csv` (uma linha por classificador), `f1_por_categoria.csv` (categorias por modelo), `concordancia_entre_modelos.csv` (agreement e Kappa par a par) e `metricas_classificacao.json` (consolidado, com matrizes de confusão).

### Avaliação de geração com quatro modelos (frente reportada no artigo)

Material completo em `resultados/geracao/` (ver o `README.md` da pasta). Resumo:

- **Respostas congeladas:** `coleta_<modelo>.csv`, 40 perguntas por modelo (Mistral 7B, Qwen2.5 7B, Llama 3.1 8B e Gemma 2 9B, todos em Q4_K_M), sobre o corpus congelado `corpus_snapshot.csv` (152 discursos de maio de 2025).
- **Anotação humana cega:** `anotacao_geracao.csv` (sem o nome do modelo), `codebook_anotacao.md` e a chave `_chave_modelos.csv`. Reteste de 31% em `anotacao_geracao_reteste.csv`.
- **Métricas:** `python scripts/metricas_geracao.py` recalcula a tabela do artigo e grava `metricas_geracao.json`, `comparativo_geracao.csv` e `tabela_comparativo_modelos.tex`, com Kappa intra-anotador e concordância com o LLM-juiz quando esses arquivos existem.
- **LLM-juiz:** `python scripts/juiz_geracao.py --modelo <nome>` (sinal secundário; a nota humana é a referência).
- **Nova coleta:** `python scripts/coletar_avaliacao.py --recuperador palavra-chave|faiss`. As saídas vão para subpastas e não sobrescrevem as coletas congeladas.

### Dimensão 3: qualidade factual (4.3)

- **Script:** `scripts/avaliar_factual.py`. Gera cenários cuja resposta de referência é computada de forma determinística do corpus, roda o agente real (`gerar_resposta_discurso`, de `src/ai/local_llm_handler.py`) e atribui um veredito automático preliminar por presença dos fatos-chave.
- **Escopo:** experimento exploratório anterior (22 cenários sobre maio de 2026, veredito automático). Não é a avaliação de geração reportada no artigo, que está em `resultados/geracao/`; fica versionado como registro.
- **Saídas versionadas:** `resultados/factual/avaliacao_factual.csv` (com a coluna `veredito_revisado` em branco para revisão humana) e `resultados/factual/avaliacao_factual.resumo.json`.
- **Contexto injetado por cenário:** `resultados/factual/contexto_cenarios.jsonl` traz, para cada um dos 22 cenários, o prompt exato enviado ao agente (estatísticas agregadas e fontes recuperadas) e os códigos das fontes. O contexto não depende do LLM: foi reconstruído a partir do corpus SQLite por `scripts/exportar_contexto_factual.py`, sem reexecutar o agente, e o script só grava se os cenários reconstruídos forem idênticos aos do CSV. Execuções futuras de `avaliar_factual.py` gravam esse arquivo junto com o CSV.

### Dimensão 4: rastreabilidade de citações (4.4)

- **Script principal:** `scripts/avaliar_rastreabilidade_corpus.py`. Roda consultas pelo mesmo caminho do app, mede cobertura de citação e integridade referencial contra o corpus e sinaliza extrapolações (citações *dangling* e candidatos a incompatibilidade semântica).
- **Saídas versionadas:** `resultados/rastreabilidade/traces_rastreabilidade.jsonl` (traces brutos) e `resultados/rastreabilidade/metricas_rastreabilidade.json`.
- **Wrapper de linha de comando:** `scripts/avaliar_rastreabilidade.py`, que lê `logs/qa_trace.jsonl` e imprime as métricas. A lógica de cálculo fica em `src/utils/rastreabilidade.py`, reutilizada também pela interface.

**Nota conceitual (central para esta dimensão).** A integridade referencial verifica se o identificador citado (`[D1]`, `[V1]`) existe entre as fontes recuperadas e no corpus. Ela não verifica se a fonte sustenta semanticamente a afirmação do agente. Os dois eixos são distintos. Uma citação pode ser referencialmente íntegra (o identificador existe) e ainda assim não sustentar a asserção do ponto de vista semântico. A checagem semântica é heurística (sobreposição de termos entre a frase citante e o resumo da fonte), reportada à parte e fora da métrica de integridade.

---

## Ambiente de inferência

Todos os LLMs rodaram localmente no LM Studio, servidor compatível com a API OpenAI (`LOCAL_LLM_BASE_URL`, padrão `http://localhost:1234/v1`, ver `.env.example`). Versão do LM Studio: [PREENCHER: versão do LM Studio].

### Modelos

Todos em quantização Q4_K_M. O identificador é o nome exposto pelo LM Studio, como gravado na coluna `modelo` de `resultados/geracao/coleta_*.csv`.

| Modelo | Identificador no LM Studio | Uso |
|---|---|---|
| Mistral 7B Instruct v0.3 | `mistralai/mistral-7b-instruct-v0.3` | geração; classificação (`Mistral-7B`); modelo padrão do app (`src/config/settings.py`) |
| Qwen2.5 7B Instruct 1M | `qwen2.5-7b-instruct-1m` | geração |
| Llama 3.1 8B Instruct | `meta-llama-3.1-8b-instruct` | geração; classificação (`Llama-3.1-8B`) |
| Gemma 2 9B IT | `gemma-2-9b-it` | geração; classificação (`Gemma-2-9B`) |

Os rótulos entre parênteses são os nomes usados em `resultados/metricas/comparativo_modelos.csv`. A quantização Q4_K_M está registrada em `resultados/geracao/manifesto.json` (`condicao.quantizacao`) e na coluna `quantizacao` da coleta do Mistral; nas coletas do Qwen, do Llama e do Gemma essa coluna ficou vazia.

### Parâmetros de geração

| Etapa | `temperature` | `seed` | Origem |
|---|---|---|---|
| Geração (4 modelos) | 0,1 | 42, enviada no payload | `scripts/coletar_avaliacao.py` (variáveis `LLM_EVAL_TEMPERATURE` e `LLM_SEED`); valores gravados nas colunas `temperatura` e `seed` de cada coleta |
| Classificação temática | 0 | não enviada | `src/eval/classificador_llm.py` (`classificar_llm`) |
| Qualidade factual | 0 | não enviada | `scripts/avaliar_factual.py` (chamada a `gerar_resposta_discurso`) |
| LLM-juiz | 0 | não enviada | `scripts/juiz_geracao.py` (`--temperatura`) |
| Chat do app (fora da avaliação) | 0,2 | não enviada | `src/ai/local_llm_handler.py` (`gerar_resposta_discurso`) |

- **Seed efetiva:** na coleta de geração, a seed 42 foi enviada, mas a opção de seed aleatória do LM Studio a sobrescreveu. A geração não foi determinística (registrado em `resultados/geracao/manifesto.json`, `condicao.seed_efetiva`).
- **Não definidos no código:** `max_tokens`, `top_p`, `top_k`, penalidade de repetição e comprimento de contexto não são enviados em nenhuma chamada; valem os da configuração do modelo no LM Studio. [PREENCHER: max_tokens, top_p, top_k e comprimento de contexto configurados no LM Studio]
- **Orçamento de contexto do prompt:** até 15 fontes (`MAX_FONTES_PROMPT`) e corte em 7.000 caracteres do bloco de fontes (`MAX_CHARS_CONTEXTO_PROMPT`), em `src/config/constants.py`, dimensionados para um contexto de 4.096 tokens.
- **Streaming:** a coleta de geração usa streaming para medir a latência até o primeiro token (`gerar_resposta_qa` em `src/ai/local_llm_handler.py`).

### Prompt de classificação

Versão `fewshot-v1` (`PROMPT_VERSAO` em `src/eval/classificador_llm.py`), registrada em cada predição (coluna `prompt_versao` de `resultados/metricas/predicoes_classificacao_llm.csv`). Os exemplos few-shot do prompt são ilustrativos, escritos para demonstrar a tarefa: não são discursos do corpus e não têm interseção com o gabarito.

### Hardware

Registrado em `resultados/geracao/manifesto.json` (`condicao.hardware`):

- CPU: AMD Ryzen 7 5700X (8 núcleos)
- GPU: NVIDIA RTX 4060 Ti, 8 GB de VRAM
- RAM: 32 GB
- Sistema operacional: Windows 64-bit

---

## Testes

Os testes automatizados (`pytest`) cobrem processamento de dados, votações, LLM local, o subpacote RAG, as métricas de rastreabilidade, as métricas de classificação e utilidades.

```bash
pytest -v
```

---

## Funcionalidade de RAG semântico (presente no código)

O subpacote `src/rag/` implementa uma busca semântica opcional sobre os discursos. Esta seção descreve o que existe no código, sem afirmar seu papel na avaliação do artigo.

O fluxo recupera o texto integral do pronunciamento (`senado_texto.py`, com fallback para o `Resumo`), quebra em trechos com sobreposição (`chunker.py`), gera embeddings em português normalizados em CPU (`embedder.py`), indexa em FAISS (`vectorstore.py`, `IndexFlatIP` com metadados em parquet) e recupera os trechos mais similares para compor o contexto citável (`retriever.py`, `rag_chat.py`). O índice vetorial e o cache de modelos ficam fora do versionamento (`vectorstore/` no `.gitignore`).

O chat conversacional do artefato usa recuperação de fontes por palavra-chave. O modo RAG semântico é um caminho alternativo, opcional, disponível no código.

---

## Execução do artefato (opcional)

Esta seção é secundária. Não é necessária para inspecionar dados, scripts ou resultados de avaliação.

Pré-requisitos: Python 3.10+ e um servidor compatível com a API OpenAI rodando localmente (por exemplo, LM Studio, com um modelo instruído carregado no endpoint local).

```bash
python -m venv venv
source venv/bin/activate        # Windows: .\venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # ajuste endpoint e modelo do LLM local, se necessário
streamlit run src/app/app_streamlit.py
```

Parâmetros do LLM local e do RAG são definidos por variáveis de ambiente (ver `.env.example`). Não versione segredos: o `.env` está no `.gitignore`.

---

## Estrutura do projeto

```
.
├── src/
│   ├── app/           # interface Streamlit (app_streamlit.py) e painel de rastreabilidade
│   ├── data/          # coleta, processamento e persistência (db.py, data_processing.py, votacoes_handler.py)
│   ├── ai/            # LLM local: retrieval de fontes, citação e trace (local_llm_handler.py)
│   ├── eval/          # avaliação: categorias, classificador LLM e métricas
│   ├── rag/           # busca semântica opcional (FAISS)
│   ├── utils/         # utilidades, logging e núcleo das métricas de rastreabilidade
│   └── config/        # settings e constantes
├── scripts/           # coleta do corpus e scripts de avaliação por dimensão
├── resultados/        # saídas versionadas (etl, gabarito, metricas, geracao, factual, rastreabilidade)
├── tests/             # testes automatizados (pytest)
├── logs/              # traces de execução (qa_trace.jsonl versionado; *.log fora do versionamento)
├── requirements.txt
├── .env.example
└── README.md
```

---

## Contato

Informações de contato disponíveis na versão não anônima.
