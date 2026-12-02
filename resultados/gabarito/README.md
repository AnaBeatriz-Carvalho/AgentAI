# Gabarito da classificação temática

Rótulos humanos dos 180 discursos usados na avaliação da classificação temática (dimensão 4.2). Toda anotação nesta pasta é humana. Nenhum rótulo foi gerado ou sugerido por modelo.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `anotacao_discursos.csv` | Modelo em branco: 180 discursos da amostra estratificada, com `categoria`, `confianca` e `observacao` vazias. |
| `anotacao_discursos.manifesto.json` | Parâmetros da amostragem: semente 42, 18 discursos por estrato em 10 estratos, população elegível e período do corpus. |
| `anotacao_discursos_categorizado.csv` | **Anotação final.** Rótulo em `categoria` para os 180 discursos. É o gabarito de todas as métricas versionadas em `resultados/metricas/`. |

Os dois CSV têm os mesmos `id_discurso`, na mesma ordem, com o mesmo `resumo`.

## Qual arquivo é lido como gabarito

- `scripts/metricas_classificacao.py` lê `anotacao_discursos_categorizado.csv` (constante `CSV_GABARITO_PADRAO`, argumento `--gabarito`). O script recusa o modelo em branco: aborta se a coluna `categoria` estiver vazia.
- `scripts/classificar_llm.py` lê `anotacao_discursos.csv` apenas para obter os ids dos discursos a classificar. Não usa rótulos.
- `src/eval/metricas.py` não lê arquivos. Contém só as funções de cálculo (acurácia, F1, Kappa, matriz de confusão), chamadas pelo script acima.

## Anotação

- **Anotador:** único. Não houve segundo anotador, portanto não há concordância interanotador.
- **Unidade de anotação:** o `resumo` oficial do pronunciamento. `data` e `parlamentar` servem só de contexto.
- **Rótulo:** exatamente uma das 10 categorias de `src/eval/categorias.py`: Saúde, Educação, Infraestrutura, Segurança, Economia, Meio Ambiente, Relações Exteriores, Trabalho, Política/Institucional, Outros. As oito primeiras entram no F1 por categoria; Política/Institucional e Outros são operacionais.
- **Protocolo:** `protocolo-anotacao-AgentAI.md`, citado em `src/eval/categorias.py`. [PREENCHER: versionar o protocolo/codebook de classificação ou indicar onde ele está disponível]
- **Estratos x rótulos:** os estratos da amostragem vêm do baseline por palavras-chave (ver o manifesto). O rótulo verdadeiro é o da anotação humana.

## Colunas `confianca` e `observacao`

Não foram preenchidas na anotação final: estão vazias nas 180 linhas de `anotacao_discursos_categorizado.csv`.
