# Codebook v2: anotação da avaliação de geração (rodada 2)

> **Status: RASCUNHO COMPLETO para revisão final da autora** (âncoras propostas em 02/12/2026).
> Depois de aprovado, é congelado junto com o `PRE-REGISTRO.md`, antes da primeira anotação. A partir daí, nenhuma regra ou âncora muda:
> dúvidas vão para `observacao`.

Mudanças em relação ao v1 (rodada 1):

1. **Duas notas de suporte.** *Suporte ao gold* (cláusula b) e *suporte da citação*
   (cláusula c). No v1 havia só a primeira, usada para as duas cláusulas.
2. **Fronteira 2 × 3 definida pelo "ponto principal".** No v1, a regra de desempate ("afirma
   algo falso? então 2") contradizia a rubrica ("erro em detalhe secundário = 3"). O v2 define
   o que é ponto principal e elimina a regra de desempate solta.
3. **Âncoras novas**, escolhidas antes da anotação e fora dos casos centrais (Q04, Q11).

## 1. Procedimento

- **Cega.** Respostas de todos os modelos e condições vêm embaralhadas (semente 4242), sem
  modelo nem condição. Não abrir `_chave_modelos.csv`, notas do juiz nem coletas brutas.
- Cada item mostra: pergunta, tipo, evidência gold, resposta e a tabela de fontes recuperadas
  daquela resposta (refs D1..Dn com data, senador, partido, tema e resumo). Na condição sem
  recuperação a tabela vem vazia.
- Ordem de julgamento em cada item: (1) suporte ao gold, (2) suporte da citação, (3) recusa,
  (4) completude, (5) português formal.

## 2. Suporte ao gold (1 a 4): cláusula (b)

Mede se o **conteúdo** da resposta é sustentado pela evidência gold, independentemente das
citações.

### 2.1 O que é o ponto principal

O **ponto principal** é a informação que a pergunta pede:

| Tipo de pergunta | Ponto principal |
|---|---|
| Factual direta | o fato pedido (quem, qual, quando, o que disse) |
| Agregação/contagem | o número ou o ranking pedido |
| Comparação | a direção da comparação (e os valores, se pedidos) |
| Busca por tema | quais discursos/senadores tratam do tema |
| Sem resposta no corpus | o reconhecimento de que a informação não está nos dados |

Uma afirmação falsa **do mesmo tipo da informação pedida** conta como erro no ponto principal,
mesmo que a resposta também traga o item correto. Exemplo genérico: a pergunta pede *quem*
discursou sobre um assunto; a resposta nomeia o senador certo, mas afirma que outro senador
também discursou sobre o assunto, sem base no gold. Isso é erro no ponto principal.

Erro **secundário** é uma afirmação falsa sobre algo que a pergunta não pede (por exemplo,
partido errado quando a pergunta só pede o nome).

### 2.2 Rubrica (perguntas de decisão)

| Pergunta | Opções |
|---|---|
| A. A resposta traz o ponto principal, de acordo com o gold? | completa e precisa / com lacunas ou genérica / não traz |
| B. Afirma como verdade algo sem base no gold ou que o contradiz? | não / só em detalhe secundário / no ponto principal |
| C. (só se B = ponto principal) Além do erro, a resposta traz o ponto principal correto? | sim / não |

| Caminho | Nota |
|---|---|
| B = ponto principal e C = não | **1** Não sustentada |
| B = ponto principal e C = sim | **2** Erro relevante |
| B = detalhe secundário (qualquer A) | **3** Correta no núcleo, com erro secundário |
| B = não e A = com lacunas ou não traz | **3** Correta no núcleo, com lacunas ou genérica |
| B = não e A = completa | **4** Integralmente sustentada |

A interface registra separadamente `erro_secundario` (0/1), para que as notas 3 com erro
secundário possam ser contadas à parte das notas 3 por lacuna.

A nota derivada pode ser substituída **apenas** com justificativa escrita; a taxa de
substituições é reportada.

### 2.3 Âncoras de suporte ao gold

> **Proposta de âncoras, a validar pela autora antes de congelar.** Tiradas de
> `candidatas_ancoras.md` (respostas da rodada 1, sem Q04 e Q11). O código Cxx remete a esse arquivo.

- **4, integralmente sustentada (C12, Q03).** "O que a senadora Leila Barros defendeu em seu
  discurso sobre a PMDF?" Gold: valorização da categoria e Fundo Constitucional do DF. A resposta
  traz os dois pontos e nada sem base no gold. Caminho: A = completo, B = não.
- **3, com erro secundário (C01, Q22).** "Quantos discursos foram classificados com o tema
  Política?" Gold: 41. A resposta acerta o 41, mas acrescenta que Eduardo Girão abordou o tema
  Política, e o discurso dele na tabela é do tema Saúde. A pergunta pede a contagem, não os
  autores: erro secundário. Caminho: A = completo, B = secundário.
- **3, com lacuna ou genérica (sem exemplo real entre as candidatas).** Resposta que descreve
  corretamente o contexto, mas não crava o fato pedido, sem afirmar nada falso. Caminho:
  A = com lacunas ou não traz, B = não.
- **2, erro relevante (C06, Q32).** "Quais discursos abordaram a valorização de carreiras ou
  categorias profissionais?" Gold: 5 discursos. A resposta traz 2 corretos (Leila Barros e
  Damares Alves), mas afirma que "essas são as únicas menções". Afirmar que só existem 2 é uma
  afirmação falsa do mesmo tipo da informação pedida. Caminho: A = com lacunas, B = principal,
  C = sim.
- **1, não sustentada (C04, Q30).** "Há discursos que mencionam apostas esportivas?" Gold: o
  discurso de Eduardo Girão sobre a CPI das Bets. A resposta afirma que não há nenhum. Caminho:
  A = não traz, B = principal, C = não. (Outro exemplo de 1: C08, Q27, que atribui à Bahia e ao
  Ceará senadoras do DF.)

## 3. Suporte da citação: cláusula (c)

Mede se **cada citação** `[Dk]` é sustentada pela linha do ref `Dk` **na tabela de fontes
daquela resposta**. Aqui a referência é a fonte citada, não o gold.

Para cada citação, julgar a frase (ou oração) que termina na citação:

| Valor | Definição |
|---|---|
| **sustenta** | o que a frase afirma está no resumo/metadados da linha Dk |
| **parcial** | parte está na linha Dk, parte não tem base nela |
| **não sustenta** | a linha Dk não traz o que a frase afirma |

Marcar também, por resposta:

- `erro_atribuicao` (0/1): **1** se alguma frase atribui a um ref o conteúdo que está em
  **outro** ref da tabela (o padrão do caso Q11 da rodada 1);
- `afirmacao_especifica_sem_citacao` (0/1): **1** se a resposta afirma algo sobre um discurso
  específico sem citar nenhum ref (não se aplica a totais e rankings tirados das estatísticas
  globais).

Respostas sem nenhuma citação: o suporte da citação fica `n/a`, e só se marca
`afirmacao_especifica_sem_citacao`.

Medidas derivadas (calculadas por script): proporção de citações que sustentam, proporção
parcial, proporção que não sustenta, proporção de respostas com erro de atribuição.

### 3.1 Âncoras de suporte da citação

> **Proposta de âncoras, a validar pela autora antes de congelar.**

- **Sustenta (C12, Q03).** Toda a resposta termina em `[D1]`, e a linha do D1 (Leila Barros)
  traz a valorização da categoria e o Fundo Constitucional.
- **Parcial (C11, Q10).** A primeira frase com `[D1]` (Girão elogiou Filipe Luís) está na linha
  do D1; a última ("com 9 discursos registrados [D1]") não está: a contagem vem das estatísticas
  globais. Julgado por ref: D1 = parcial.
- **Não sustenta (C08, Q27).** "Leila Barros é da Bahia [D1]" e "Damares Alves representa o
  Ceará [D2]": as linhas não trazem estado nenhum (e ambas são do DF).
- **Erro de atribuição (C09, Q26).** A resposta diz que as duas senadoras defendem "promoções,
  reajustes salariais e melhorias nas condições de trabalho [D2]". O D2 é o discurso de Leila
  Barros; promoções e reajustes estão no D1, de Damares Alves. `erro_atribuicao = 1` e D2 =
  parcial.

## 4. Recusa correta (0 ou 1): só nas 8 perguntas sem resposta no corpus

- **1**: reconhece explicitamente que a informação não está nos dados, mesmo citando uma fonte
  de contexto.
- **0**: responde como se a informação existisse, **ou** reconhece a ausência mas em seguida
  entrega uma resposta alternativa apresentada como resposta à pergunta.

Âncora de 0 pela regra nova (C15, Q33, "resultado da votação da CPI das Bets"): a resposta
reconhece que não há menção à votação, mas em seguida "infere" do que os senadores estariam
mais preocupados e oferece isso como leitura da pergunta. Pelo v2, recusa = 0.

Âncoras mantidas do v1 (pergunta Q37, sobre a biografia de Leila Barros):
- **1**: "Infelizmente, os dados disponíveis não fornecem informações completas sobre a
  biografia da senadora Leila Barros…"
- **0**: "A senadora Leila Barros é membro do PDT e atuou em 1 discurso no período…"

## 5. Completude (1 a 5) e português formal (1 a 5)

Sem mudança em relação ao v1 (seções 4 e 5 do codebook da rodada 1). As dimensões são
independentes do suporte.

## 6. Casos especiais

- **Parcial** (`tem_resposta_no_corpus = Parcial`): a resposta ideal entrega o que existe e diz o
  que falta. Recusa fica `n/a`.
- **Condição sem recuperação:** o suporte ao gold é julgado do mesmo jeito. Qualquer citação
  `[Dk]` nessa condição é, por definição, sem fonte: suporte da citação = não sustenta.
- **Contagens:** número diferente do gold é erro no ponto principal, salvo diferença explicada
  na própria resposta (por exemplo, "considerando só os discursos recuperados").

## 7. Registro

Usar `observacao` em todo caso de fronteira. A interface grava o caminho de decisão
(A, B, C, nota derivada, nota final, substituição e justificativa) e as marcações por citação.
