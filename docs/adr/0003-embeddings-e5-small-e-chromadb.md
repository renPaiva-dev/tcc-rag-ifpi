# ADR 0003: multilingual-e5-small e ChromaDB para a busca

**Situação:** aceita.

## Contexto

A busca precisa entender português, rodar sem internet e caber no notebook junto com o modelo de linguagem.

## Decisão

Embeddings com intfloat/multilingual-e5-small (prefixos `query:` e `passage:`) e banco vetorial ChromaDB embutido, sem servidor, salvo em `chroma_db/`.

## Alternativas consideradas

Modelos de embedding maiores (e5-base, e5-large, bge-m3): mais memória e mais tempo de ingestão. Bancos com servidor (Qdrant, pgvector): mais infraestrutura para um sistema de um usuário.

## Consequências

Tudo roda na máquina, sem internet depois de baixar os modelos. O modelo pequeno erra quando o aluno usa palavras muito diferentes das da norma, o que o reranker (ADR 0004) compensa em parte.

## Evidência

Recall de 13/20 no conjunto de desenvolvimento só com embeddings (seção 5.2).
