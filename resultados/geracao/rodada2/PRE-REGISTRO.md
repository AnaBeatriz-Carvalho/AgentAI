# Pré-registro da rodada 2 (avaliação de geração e fechamento da classificação)

> **Status: RASCUNHO COMPLETO para revisão final da autora.** Em 02/12/2026 a autora delegou o
> preenchimento das decisões; os itens **[DECIDIDO]** registram a opção adotada e o motivo. Depois
> da revisão final, este documento é commitado **antes** da primeira coleta. O hash desse commit
> é o registro de que o protocolo foi fixado antes de qualquer resultado.
>
> Data do rascunho: 02/12/2026. Prazo da proposta: abril de 2027.

## 1. Por que existe uma rodada 2

A rodada 1 (coletas de 08/06/2026, anotação de 27/10/2026, reteste de 04/11/2026) deixou
lacunas que o texto da proposta não consegue resolver só com redação:

| Lacuna da rodada 1 | Como a rodada 2 resolve |
|---|---|
| Seed sobrescrita pelo LM Studio, sem `max_tokens` | Teste de determinismo antes de cada coleta; `max_tokens` fixo; condição gravada em JSON |
| Avaliou só a recuperação por palavra-chave, não o FAISS do chat ao vivo | Condição FAISS |
| Hipótese (b) promete comparação com e sem recuperação, que não foi feita | Condição sem recuperação |
| Suporte semântico medido contra o gold, mas usado também para a cláusula (c) | Duas notas: suporte ao gold (b) e suporte da citação (c) |
| Âncora Q04 revista depois da anotação; conflito entre a regra "afirma algo falso = 2" e a rubrica "erro secundário = 3" | Codebook v2 congelado antes da anotação, com âncoras novas e a fronteira 2 × 3 definida |
| Reteste 8 dias depois, abaixo do protocolo | Reteste 4 semanas depois |
| Coletas FAISS de outubro geradas todas pelo Mistral (bug do `--modelo`) | Script corrigido: pede o modelo informado e aborta se outro responder |
| Prompt pedia "sempre traga ângulo útil", contra a recusa; estatísticas globais misturadas às fontes (Q04) | Prompt v2 |

**[DECIDIDO] Papel da rodada 1 no texto.** A rodada 1 é reportada como estudo exploratório que
motivou este protocolo (o caso Q11 e a saturação das métricas automáticas continuam como achados
exploratórios). A rodada 2 é a avaliação principal.

## 2. O que fica fixo

- **Corpus:** `resultados/geracao/corpus_snapshot.csv` (152 discursos, 05 a 16/05/2025, sem texto
  integral). O hash SHA-256 é gravado em cada coleta.
- **Perguntas:** `resultados/geracao/perguntas.json` (40 perguntas: 14 factuais diretas,
  8 agregação/contagem, 6 comparação, 4 busca por tema, 8 sem resposta; com `gold_ids`).
  Nenhuma pergunta é alterada, incluída ou excluída depois de ver as respostas.
- **Prompt:** v2 (`_prompt_qa_v2` em `src/ai/local_llm_handler.py`). O hash do template é
  gravado em cada coleta.
- **Geração:** temperatura 0,1; seed 42; `max_tokens` 512; streaming ligado (para medir
  latência até o 1º token).
- **Recuperação:** k = 15 fontes (`MAX_FONTES_PROMPT`). FAISS com
  `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, o encoder do artefato.
- **Hardware e runtime:** Ryzen 7 5700X, 32 GB RAM, RTX 4060 Ti 8 GB, LM Studio. Parâmetros de
  carga iguais para todos os modelos e anotados abaixo **antes** da primeira coleta:
  - comprimento de contexto: **8.192 tokens** (o maior prompt estimado da rodada 1 tem cerca de
    2.700 tokens; 8.192 deixa folga para os 512 de saída e para tokenizadores diferentes);
  - slots paralelos: **1** (a coleta é sequencial);
  - camadas na GPU: **todas**, se couber nos 8 GB; se não couber, registrar o número usado
    para cada modelo no histórico (seção 10);
  - flash attention: **ligado**;
  - seed aleatória **desligada** nas configurações de cada modelo.

**[DECIDIDO] Prompt v2 também no chat da aplicação.** O chat por palavra-chave passa a usar o
prompt v2, temperatura 0,1 e `max_tokens` 512, os mesmos da avaliação. O chat RAG (caminho
primário ao vivo) passa a usar as mesmas regras de resposta, temperatura e `max_tokens`.
**Diferença declarada:** o chat RAG ao vivo recupera trechos do texto dos discursos no índice
FAISS completo (k = 5), sem o bloco de estatísticas globais; a condição FAISS da avaliação usa o
mesmo encoder sobre os resumos do snapshot congelado (k = 15), com o prompt v2 completo. A
condição FAISS aproxima o caminho ao vivo, mas não é idêntica a ele, e o texto deve dizer isso.

## 3. Condições e modelos

Modelos (todos em **Q4_K_M**): Mistral 7B Instruct v0.3 (modelo do artefato), Qwen2.5 7B
Instruct, Llama 3.1 8B Instruct (baixar de novo o arquivo Q4_K_M), Gemma 2 9B Instruct.

Condições de recuperação: `palavra-chave`, `faiss`, `nenhum` (sem fontes no prompt; as
estatísticas globais permanecem).

**[DECIDIDO] Opção A.**

| Opção | Coleta | Anotação | Esforço estimado de anotação* |
|---|---|---|---|
| **A (recomendada)** | 4 modelos × 3 condições = 480 respostas | Mistral nas 3 condições + os outros 3 modelos em FAISS = 240 | ~4 h + reteste ~1,5 h |
| B | 480 | todas as 480 | ~8 h + reteste ~2,5 h |
| C | só FAISS e nenhum | 4 × 2 = 320 | ~5,5 h + reteste ~2 h |

\* Pela rodada 1: 160 respostas em cerca de 2 h 35 min.

Na opção A, as coletas não anotadas ainda entram nas métricas automáticas. A comparação com e
sem recuperação (hipótese b) e palavra-chave × FAISS fica no Mistral; a comparação entre
modelos fica no caminho FAISS, que é o do chat ao vivo.

**[DECIDIDO] A condição sem recuperação mantém as estatísticas globais.** Elas são agregados do
corpus, não recuperação, e retirá-las mudaria o prompt além do fator estudado. O texto deve
dizer que "sem recuperação" significa "sem fontes de discursos no prompt".

## 4. Procedimento de coleta

1. Commitar todo o código e este pré-registro. O JSON de condição registra se havia alterações
   não commitadas; a coleta oficial deve sair com `alteracoes_nao_commitadas: false`.
2. Para cada modelo: carregar no LM Studio com os parâmetros da seção 2 e rodar
   `scripts/coletar_avaliacao.py --prompt v2` nas condições definidas (comandos em
   `COMANDOS.md`).
3. O script aborta se: o modelo pedido não estiver carregado; a quantização divergir; outro
   modelo responder; o teste de determinismo falhar.
4. **Falha de determinismo persistente** (seed desligada e mesmo assim respostas diferentes):
   rodar 3 execuções da condição (`--execucao 1..3`) com `--sem-teste-determinismo`; anotar
   apenas a execução 1; reportar a variação das métricas automáticas entre as 3.
5. **Erro de geração** (`[ERRO_GERACAO]` em alguma linha): refazer a coleta inteira como nova
   execução; a anterior fica no repositório e o motivo vai para o histórico. Nenhuma pergunta
   é refeita isoladamente.
6. Nada coletado é apagado. Toda coleta descartada fica registrada no histórico com o motivo.

## 5. Anotação

- Codebook: `codebook_anotacao_v2.md`, congelado junto com este documento. **Nenhuma errata
  depois do início da anotação.** Dúvidas viram registro em `observacao`, não mudança de regra.
- Cega: respostas de todas as condições e modelos embaralhadas juntas (semente **4242**), sem
  modelo nem condição visíveis.
- Notas por resposta: suporte ao gold (1 a 4), suporte da citação (por citação, ver codebook),
  completude (1 a 5), português formal (1 a 5) e recusa correta (0/1) nas 8 perguntas sem resposta.
- Revisão depois da rodada 1 de anotação: **não permitida**. Se um erro material de
  preenchimento for detectado (clique errado, por exemplo), a correção é registrada com data,
  item, valor antigo, valor novo e motivo, e a análise é reportada com e sem a correção.
- Exemplos-âncora: tirados das respostas da rodada 1 (já conhecidas), **não** de perguntas
  usadas como casos centrais (Q04 e Q11 não são âncoras).

## 6. Confiabilidade

- **Reteste intra-anotador:** 4 semanas depois do fim da rodada 1 de anotação. Amostra de 30%
  das respostas anotadas, estratificada por tipo de pergunta e condição, semente **2027**,
  sorteada antes da anotação. Mesma interface, ordem de apresentação diferente, sem acesso às
  notas da rodada 1.
- Métricas: concordância exata, concordância ±1, kappa de Cohen e kappa ponderado quadrático
  (suporte ao gold); kappa simples (suporte da citação e recusa).
- **LLM-juiz:** Qwen2.5 14B Instruct, temperatura 0, mesmo codebook, notas de suporte ao gold.
  Reporta-se só a concordância humano × juiz.
- **[DECIDIDO] Segundo anotador: opcional.** Se houver alguém disponível até março, essa pessoa
  anota às cegas as primeiras 40 linhas de `anotacao_r2_reteste.csv` (já sorteadas e
  estratificadas), com o mesmo codebook, para um kappa interanotador. Sem isso, a limitação
  continua declarada.

## 7. Métricas e análise (fixadas agora)

**Cláusula (b), qualidade factual:**
- primária: média do suporte ao gold e proporção de respostas com suporte ≥ 3, por modelo e
  condição;
- recusa correta (n/8) por modelo e condição;
- comparação com × sem recuperação (Mistral): diferença pareada por pergunta.

**Cláusula (c), rastreabilidade:**
- automáticas: integridade referencial, alucinação referencial, cobertura de citação
  (respostas com ≥ 1 citação válida), todas também segmentadas por tipo de pergunta;
- anotada: proporção de citações sustentadas pela linha do ref citado e proporção de
  respostas com ao menos um erro de atribuição (conteúdo de um discurso atribuído a outro).

**Custo:** mediana de tokens/s e de latência até o 1º token (válidas só dentro da rodada 2).

**Incerteza:** intervalo de confiança de 95% por bootstrap das diferenças pareadas, reamostrando
perguntas (2.000 reamostragens, semente 2027). Com 40 perguntas, os resultados são descritivos:
não se afirma significância nem dominância. Uma diferença entre modelos ou condições só é
descrita como diferença quando o intervalo exclui zero **e** é maior que a variação
intra-anotadora observada no reteste.

**Proibido depois de ver os dados:** trocar a métrica primária, excluir perguntas, mudar as
faixas da escala, escolher outro caso central sem dizer que foi escolhido depois.

## 8. Classificação temática (fechamento, sem nova coleta)

As predições usam temperatura 0 e o script de classificação já pede o modelo informado; não há
motivo técnico para recoletar.

- **[DECIDIDO] Métrica primária: Macro-F1 sobre as 10 classes**, como no README do gabarito e no
  artigo submetido; o Macro-F1(8) vira leitura secundária. Como os valores já são conhecidos, o
  texto deve dizer que a escolha segue o padrão da área, não o resultado.
- **Confiabilidade:** kappa intra-anotador entre `anotacao_discursos_categorizado.csv` e
  `anotacao_discursos_reteste.csv` (180 itens), por `scripts/confiabilidade_classificacao.py`
  (resultado em `resultados/metricas/confiabilidade_gabarito.json`). Reportar também a data das
  duas rodadas e o intervalo entre elas. Este cálculo é anterior a este pré-registro e é
  declarado como tal.
- O gabarito final continua sendo a primeira passada. O reteste mede estabilidade; não substitui
  rótulos.

## 9. Cronograma

| Etapa | Quando |
|---|---|
| Revisão e commit deste pré-registro e do codebook v2 | dezembro/2026 |
| Coletas (4 modelos × condições) | dezembro/2026 |
| Anotação rodada 1 | até início de janeiro/2027 |
| Reteste (4 semanas depois) | fevereiro/2027 |
| Métricas, texto e revisão | fevereiro a março/2027 |
| Proposta final | abril/2027 |

## 10. Histórico de alterações deste documento

| Data | Alteração |
|---|---|
| 02/12/2026 | Rascunho inicial. |
| 02/12/2026 | Decisões preenchidas por delegação da autora; âncoras propostas no codebook v2. |
