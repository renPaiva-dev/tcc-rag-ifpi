# ADR 0001: RAG em vez de ajuste fino do modelo

**Situação:** aceita.

## Contexto

As normas mudam (resoluções novas a cada ano) e cada resposta precisa citar o artigo de onde veio. Um modelo de 4B parâmetros, sozinho, acertou menos de um terço das perguntas do gabarito e inventou a fonte em todas as respostas.

## Decisão

Usar geração aumentada por recuperação: o sistema busca os trechos das normas e o modelo responde só com base neles, citando o rótulo de cada trecho.

## Alternativas consideradas

Ajuste fino (*fine-tuning*) do modelo com as normas: exigiria GPU para treino, um conjunto de perguntas e respostas para treinar e um novo treino a cada mudança de norma, e ainda não daria a fonte de cada afirmação.

## Consequências

Atualizar uma norma é só reindexar o PDF (`src/ingest.py`). A qualidade passa a depender da busca: quando o trecho certo não vem, o modelo recusa ou erra.

## Evidência

Sem RAG, o Qwen3 4B acertou 28,9% das 38 perguntas respondíveis e alucinou nas 47 respostas; com RAG e reranker, 78,9% de acurácia e 4,3% de alucinação (monografia, seções 5.3 e 5.7).
