# ADR 0011: Ajustes só no conjunto de desenvolvimento

**Situação:** aceita.

## Contexto

Ajustar o sistema olhando as perguntas da avaliação faz o resultado parecer melhor do que é.

## Decisão

Todas as escolhas (reranker, limiar, número de trechos, expansão da pergunta) são feitas no conjunto de desenvolvimento (`eval/dev.csv`) e nas perguntas da calibração. O gabarito (`eval/perguntas.csv`, 47 perguntas) foi fechado antes da avaliação e não é usado para ajustar nada. As mudanças feitas depois de ver um resultado são declaradas.

## Alternativas consideradas

Ajustar e avaliar no mesmo conjunto.

## Consequências

Uma melhoria pode não aparecer no gabarito: a versão 2 da busca subiu o recall de 25 para 30 de 33 no desenvolvimento e não melhorou a acurácia no gabarito.

## Evidência

Seções 4.7 e 5.9.
