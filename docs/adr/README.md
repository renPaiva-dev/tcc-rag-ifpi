# Registros de decisão (ADR)

Cada arquivo registra uma decisão de arquitetura: o problema, a escolha, as alternativas
e o que ela custou. Os números vêm das avaliações descritas na monografia.

| ADR | Decisão |
| --- | --- |
| [0001](0001-rag-em-vez-de-ajuste-fino.md) | RAG em vez de ajuste fino do modelo |
| [0002](0002-modelo-local-por-padrao.md) | Modelo local por padrão, API como opção |
| [0003](0003-embeddings-e5-small-e-chromadb.md) | multilingual-e5-small e ChromaDB para a busca |
| [0004](0004-reranker-bge.md) | Reranker bge-reranker-v2-m3 sobre 20 + 10 candidatos |
| [0005](0005-limiar-de-similaridade.md) | Recusar sem chamar o modelo abaixo de um limiar |
| [0006](0006-um-trecho-por-artigo.md) | Um trecho por artigo, com o rótulo de citação |
| [0007](0007-vagas-reservadas-para-o-ppc.md) | Vagas reservadas para o PPC do curso do aluno |
| [0008](0008-contas-do-suap-em-codigo.md) | Contas da situação do aluno feitas em código |
| [0009](0009-dados-do-suap-so-nas-perguntas-sobre-o-aluno.md) | Dados do SUAP só nas perguntas sobre o aluno |
| [0010](0010-memoria-por-reescrita-da-pergunta.md) | Memória de conversa pela reescrita da pergunta |
| [0011](0011-desenvolvimento-separado-do-gabarito.md) | Ajustes só no conjunto de desenvolvimento |
