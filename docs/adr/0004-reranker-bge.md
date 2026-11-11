# ADR 0004: Reranker bge-reranker-v2-m3 sobre 20 + 10 candidatos

**Situação:** aceita.

## Contexto

A busca por embeddings compara pergunta e trecho separadamente e perdia o trecho certo em perguntas com vocabulário diferente do da norma.

## Decisão

A busca traz 20 candidatos das normas gerais e 10 do PPC do curso, e o cross-encoder BAAI/bge-reranker-v2-m3, que lê pergunta e trecho juntos, escolhe os 4 + 2 que vão para o prompt.

## Alternativas consideradas

Sem reranker (13/20 no desenvolvimento) e o mmarco-mMiniLMv2, menor e mais rápido (16/20), usado só na versão pública sem GPU.

## Consequências

No gabarito, o reranker levou a acurácia de 64,5% para 78,9% e o recall da busca de 71,1% para 86,8%, mas dobrou o tempo médio de resposta (de 5,0 s para 10,4 s), porque divide a GPU de 6 GB com o modelo de linguagem (seções 5.3 e 5.8). Em calendário e PPC, a diferença foi de uma pergunta em 16, sem significância (seção 5.12).

## Evidência

Escolhido no conjunto de desenvolvimento, nunca no gabarito: recall de 17/20 (seção 5.2).
