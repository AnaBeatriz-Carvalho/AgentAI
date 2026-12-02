# Rastreabilidade de maio/2026 (verificação funcional, não reportada)

Saída de `scripts/avaliar_rastreabilidade.py` sobre 32 consultas do `logs/qa_trace.jsonl`
(maio/2026). Serviu para validar a instrumentação de ponta a ponta. **Não é a medição reportada
na proposta:** as métricas de rastreabilidade reportadas (integridade, cobertura de citação por
tipo de pergunta, suporte da citação e erro de atribuição) são calculadas sobre as 40 perguntas
da avaliação de geração, em `resultados/geracao/rodada2/metricas_r2.json`. O campo
`integridade_referencial_meta` (0,8) é de uma versão antiga do protocolo, que fixava limiares.
