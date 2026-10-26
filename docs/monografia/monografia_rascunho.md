# Monografia — Assistente Acadêmico RAG do IFPI (rascunho)

Oct 26, 2026 · @Renato

## Resumo

As normas acadêmicas do Instituto Federal do Piauí (IFPI) estão espalhadas em resoluções longas, e assistentes de inteligência artificial genéricos respondem sobre elas inventando regras e artigos. Este trabalho desenvolve e avalia um assistente que responde dúvidas de alunos de graduação com base apenas nos documentos oficiais, citando documento, artigo e página, e recusando o que os documentos não cobrem. O sistema usa geração aumentada por recuperação (RAG): 17 documentos (resoluções institucionais e Projetos Pedagógicos de 9 cursos do campus Teresina Central) são divididos em 1.815 trechos, indexados com embeddings multilíngues e buscados com um reranker; um modelo de linguagem de 4 bilhões de parâmetros (Qwen3), executado localmente, redige a resposta. Tudo roda em um computador comum, sem custo e sem enviar dados dos alunos a serviços externos. A avaliação usou 47 perguntas com gabarito definido antes dos testes. Sem RAG, o modelo acertou 28,9% das perguntas respondíveis e alucinou em todas as respostas. Com RAG, a acurácia foi de 64,5% e a taxa de alucinação de 19,1%; com o reranker, 78,9% e 4,3%, com recall da busca de 86,8% e tempo médio de 10,4 s. Os resultados indicam que a qualidade da recuperação é o principal fator de desempenho e que um modelo pequeno e local é viável para esse tipo de assistente.

**Palavras-chave:** geração aumentada por recuperação; modelos de linguagem; assistente acadêmico; alucinação; normas acadêmicas.

## Abstract

The academic regulations of the Federal Institute of Piauí (IFPI) are spread across long resolutions, and general-purpose AI assistants answer questions about them by inventing rules and articles. This work develops and evaluates an assistant that answers undergraduate students' questions using only the official documents, citing document, article and page, and declining questions the documents do not cover. The system uses retrieval-augmented generation (RAG): 17 documents (institutional resolutions and the course plans of 9 programs at the Teresina Central campus) are split into 1,815 passages, indexed with multilingual embeddings and retrieved with a reranker; a 4-billion-parameter language model (Qwen3), running locally, writes the answer. Everything runs on an ordinary computer, at no cost and without sending student data to external services. The evaluation used 47 questions with an answer key fixed before testing. Without RAG, the model answered 28.9% of the answerable questions correctly and hallucinated in every answer. With RAG, accuracy was 64.5% and the hallucination rate 19.1%; with the reranker, 78.9% and 4.3%, with 86.8% retrieval recall and a mean response time of 10.4 s. The results indicate that retrieval quality is the main driver of performance and that a small local model is viable for this kind of assistant.

**Keywords:** retrieval-augmented generation; language models; academic assistant; hallucination; academic regulations.

## 1 Introdução

### 1.1 Contexto e problema

A vida acadêmica de um aluno de graduação do IFPI é regida por um conjunto extenso de normas. Só a Organização Didática (Resolução Normativa nº 253/2025) tem 169 artigos sobre matrícula, trancamento, avaliação, frequência e disciplina. A ela se somam os regulamentos de TCC, estágio, atividades complementares, quebra de pré-requisito e disciplinas eletivas, a Política de Assistência Estudantil, o calendário acadêmico e o Projeto Pedagógico de cada curso (PPC).

Na prática, o aluno raramente lê esses documentos. Dúvidas simples, como "posso trancar a matrícula no primeiro período?" ou "quantas horas de atividades complementares preciso fazer?", acabam em perguntas à coordenação, a colegas ou a buscadores, com respostas nem sempre corretas. A busca por palavras-chave falha quando o aluno usa termos diferentes dos da norma, e a resposta muitas vezes depende do curso: a carga horária de atividades complementares, por exemplo, é de 100 horas em Análise e Desenvolvimento de Sistemas e de 120 horas em Radiologia.

Os assistentes baseados em grandes modelos de linguagem (LLMs) parecem uma solução natural, mas têm um problema conhecido: a alucinação, ou seja, a geração de conteúdo fluente e plausível, porém falso (JI et al., 2023). Neste trabalho, perguntado sem acesso aos documentos se é possível trancar a matrícula no primeiro período, o modelo usado respondeu "sim" e citou um "Regulamento Geral, Art. 12" que não existe; a norma real (Art. 54 da Organização Didática) exige o primeiro período concluído. Para quem toma decisões acadêmicas com base na resposta, uma regra inventada com aparência de oficial é pior do que nenhuma resposta.

A geração aumentada por recuperação (*Retrieval-Augmented Generation*, RAG) ataca esse problema: antes de responder, o sistema busca os trechos mais relevantes de uma base de documentos e instrui o modelo a responder somente com base neles (LEWIS et al., 2020). A pergunta que orienta este trabalho é: **um assistente RAG executado localmente, com modelos abertos e sem custo, consegue responder corretamente às dúvidas dos alunos sobre as normas do IFPI, citando a fonte e evitando a alucinação?**

### 1.2 Justificativa

O trabalho se justifica por três motivos:

- **Acesso à informação.** Um assistente disponível a qualquer hora reduz a distância entre o aluno e a norma e devolve, junto com a resposta, o artigo e o link do documento oficial, para que ele confira.
- **Confiabilidade.** Um assistente institucional só é útil se for confiável. Por isso o trabalho não se limita a construir o sistema: mede quanto ele acerta, quanto alucina e quando recusa, comparando-o com o mesmo modelo sem acesso aos documentos.
- **Viabilidade e privacidade.** Serviços comerciais de IA cobram por uso e recebem as perguntas dos usuários. Um sistema que roda inteiramente em um computador comum, com modelos abertos, não tem custo de operação e não envia dados dos alunos a terceiros, o que interessa a uma instituição pública sujeita à Lei Geral de Proteção de Dados (BRASIL, 2018).

### 1.3 Objetivos

**Objetivo geral:** desenvolver e avaliar um assistente acadêmico baseado em RAG, executado localmente, que responda às dúvidas de alunos de graduação do IFPI sobre as normas da instituição, citando a fonte de cada informação.

**Objetivos específicos:**

1. Reunir e preparar os documentos normativos da graduação e os PPCs dos cursos do campus Teresina Central, tratando os problemas de extração de texto dos PDFs.
2. Implementar a busca dos trechos relevantes, incluindo a separação entre normas gerais e regras específicas de cada curso.
3. Implementar a geração de respostas com citação da fonte e recusa quando a informação não estiver nos documentos.
4. Disponibilizar o assistente em uma interface de conversa.
5. Avaliar o sistema com um conjunto de perguntas e gabarito, comparando três configurações (sem RAG, RAG e RAG com reranker) quanto à acurácia, à alucinação, à qualidade da busca, às recusas e ao tempo de resposta.

### 1.4 Estrutura do trabalho

O Capítulo 2 apresenta os conceitos de modelos de linguagem, alucinação, RAG, busca vetorial e reranking. O Capítulo 3 discute trabalhos relacionados. O Capítulo 4 descreve a metodologia: documentos, arquitetura, requisitos, modelagem e protocolo de avaliação. O Capítulo 5 apresenta e discute os resultados. O Capítulo 6 traz as considerações finais, as limitações e os trabalhos futuros.

## 2 Fundamentação teórica

### 2.1 Grandes modelos de linguagem

Um modelo de linguagem estima a probabilidade da próxima palavra (mais precisamente, do próximo *token*) dado o texto anterior. Os grandes modelos de linguagem (*Large Language Models*, LLMs) atuais usam a arquitetura Transformer, baseada no mecanismo de atenção, que permite relacionar cada token com todos os outros do contexto (VASWANI et al., 2017). Treinados em grandes volumes de texto, esses modelos passam a executar tarefas a partir de instruções em linguagem natural, sem treinamento específico para cada tarefa (BROWN et al., 2020).

O tamanho do modelo é medido em parâmetros. Modelos de centenas de bilhões de parâmetros exigem infraestrutura de nuvem; modelos de poucos bilhões, combinados com quantização (representação dos pesos com menos bits), rodam em uma placa de vídeo doméstica. Este trabalho usa o Qwen3 de 4 bilhões de parâmetros, um modelo aberto com suporte a português (YANG et al., 2025), quantizado em 4 bits e executado pelo Ollama.

### 2.2 Alucinação

Alucinação é a geração de conteúdo sem sentido ou infiel à fonte, apresentado com a mesma fluência do conteúdo correto (JI et al., 2023). Huang et al. (2025) distinguem a alucinação de **factualidade**, quando a resposta contradiz fatos do mundo, e a de **fidelidade**, quando contradiz o contexto ou as instruções fornecidas. As duas importam aqui: sem documentos, o modelo inventa normas (factualidade); com documentos, ainda pode ler um artigo de forma errada (fidelidade).

A alucinação decorre da própria forma como o modelo gera texto: ele produz a continuação mais provável, e não a verdadeira. Sobre normas específicas de uma instituição, que aparecem pouco ou nada nos dados de treinamento, a continuação mais provável tende a ser uma regra genérica com aparência oficial, incluindo números de artigo inventados.

### 2.3 Geração aumentada por recuperação (RAG)

A RAG combina um componente de **recuperação**, que busca documentos relevantes para a pergunta, com um componente de **geração**, que redige a resposta condicionada a esses documentos (LEWIS et al., 2020). Em vez de depender do que o modelo memorizou, a resposta passa a se apoiar em uma base de conhecimento externa, que pode ser atualizada sem retreinar o modelo e permite citar a origem de cada informação.

Gao et al. (2023) descrevem a forma mais comum, chamada RAG ingênua (*naive RAG*), em três etapas: **indexação** (os documentos são divididos em trechos e convertidos em vetores), **recuperação** (os trechos mais parecidos com a pergunta são buscados) e **geração** (os trechos entram no prompt junto com a pergunta). Variantes avançadas acrescentam etapas antes ou depois da busca, como a reescrita da pergunta e o reordenamento (*reranking*) dos resultados, que este trabalho adota.

### 2.4 Embeddings e busca vetorial

Um *embedding* é um vetor de números que representa o significado de um texto, de modo que textos com sentido parecido fiquem próximos no espaço vetorial. A proximidade é medida pela similaridade de cosseno, que varia de −1 a 1. Reimers e Gurevych (2019) mostraram que redes do tipo BERT treinadas para essa tarefa produzem embeddings de frases adequados à busca semântica, e Karpukhin et al. (2020) mostraram que a recuperação densa, baseada nesses vetores, supera a busca por palavras-chave em perguntas abertas.

Na busca vetorial, cada trecho dos documentos é convertido em embedding uma única vez, na indexação; a cada pergunta, só a pergunta é convertida, e o banco vetorial devolve os trechos de maior similaridade. Este trabalho usa o modelo multilingual-e5-small (WANG et al., 2024), que gera vetores de 384 dimensões para textos em mais de cem idiomas, e o banco ChromaDB.

Como pergunta e trecho são convertidos separadamente, esse tipo de modelo (chamado *bi-encoder*) é rápido, mas perde nuances: ele aproxima textos que compartilham palavras e assunto, mesmo quando o trecho não responde à pergunta.

### 2.5 Reranking com cross-encoders

Um *cross-encoder* recebe a pergunta e o trecho juntos, na mesma entrada, e devolve uma nota de relevância. Por ler os dois ao mesmo tempo, ele captura a relação entre eles com mais precisão que a comparação de vetores, mas precisa processar cada par pergunta–trecho, o que o torna lento demais para o banco inteiro. Por isso é usado em dois estágios: a busca vetorial seleciona algumas dezenas de candidatos e o cross-encoder os reordena (NOGUEIRA; CHO, 2019). Este trabalho usa o bge-reranker-v2-m3 (BAAI, 2024), um reranker multilíngue construído sobre o modelo BGE-M3 (CHEN et al., 2024).

### 2.6 Avaliação de sistemas RAG

Um sistema RAG pode falhar em duas etapas, e uma boa avaliação separa as duas. Na **recuperação**, mede-se se o trecho que contém a resposta foi buscado, por exemplo pelo *recall* (proporção das perguntas em que o trecho correto está entre os recuperados). Na **geração**, mede-se se a resposta está correta e se é fiel aos trechos, sem acrescentar informação que eles não sustentam. Es et al. (2024) propõem o RAGAS, que usa um LLM para estimar a fidelidade e a relevância das respostas sem gabarito. Neste trabalho, por se tratar de um domínio pequeno e de alto risco, optou-se por um gabarito escrito a partir dos documentos e por julgamento manual da correção e da alucinação, complementado por métricas automáticas de busca e de citação.

## 3 Trabalhos relacionados

Os trabalhos mais próximos aplicam RAG a regulamentos de universidades, mas quase todos dependem de modelos acessados por API paga e nenhum compara, com o mesmo gabarito, o modelo sem RAG, o RAG e o RAG com reranker medindo acurácia, alucinação e recusa ao mesmo tempo. Foram selecionados oito trabalhos, cinco brasileiros, abertos e conferidos nas fontes originais.

### 3.1 Trabalhos no Brasil

**RODI (IFCE).** Brito e Silveira (2025) desenvolveram um chatbot que orienta estudantes do IFCE sobre o Regulamento da Organização Didática (trancamento, justificativa de faltas, segunda chamada). O sistema usa o Rasa, com intenções e respostas escritas à mão, sem modelo de linguagem. A avaliação mediu só a usabilidade, com o questionário SUS aplicado a 15 estudantes (média de 94). É o antecessor mais próximo deste trabalho em tema e instituição, mas não mede se as respostas estão corretas.

**Sabiá (UTFPR).** Rodrigues et al. (2025) construíram um chatbot RAG sobre o Regulamento da Organização Didático-Pedagógica, os regulamentos de TCC, estágio e atividades complementares e documentos de um curso. O banco vetorial é o ChromaDB, e sete modelos foram comparados, todos acessados pela API do OpenRouter, entre eles GPT-4o, Gemini 2.0 Flash e Qwen3-235B. A avaliação usou perguntas reais de estudantes, métricas de similaridade textual (ROUGE, BLEU, METEOR) e um LLM como juiz; a melhor nota do juiz foi 0,768. Não há medida de alucinação nem de recusa.

**UFRN.** Cabral (2025), em TCC de Engenharia de Computação, aplicou RAG ao Regulamento dos Cursos de Graduação, segmentado por artigo, com reranking. Toda a solução roda na AWS (Bedrock, com modelos como Amazon Nova e Llama 3 8B). A avaliação usou 112 perguntas geradas automaticamente e as métricas do RAGAS: com reranking, fidelidade de 0,87 a 0,88. Não houve comparação com o modelo sem RAG.

**UDESC.** Rayzer e Santos (2026) indexaram 24 normativas da UDESC e compararam um modelo local, o Llama 3.1 8B, com o Gemini 2.5 Pro via API, sem reranker. Com 24 perguntas e métricas do Ragas, a fidelidade foi de 0,81 no modelo local e 0,90 no comercial, e a correção, de 0,60 e 0,70. Os autores concluem que a qualidade do contexto recuperado limita os dois modelos, conclusão que os resultados deste trabalho confirmam.

**UFSM.** Amaral et al. (2025) combinaram RAG, reranking com ColBERTv2 e verificação factual por ontologia em um chatbot sobre serviços acadêmicos e o PPC de Engenharia de Computação, com o modelo aberto Zephyr 7B. Com 400 perguntas tiradas do PPC, a acurácia factual foi de 53,2% sem RAG, 74,5% com RAG e 82,4% com RAG e ontologia. O desenho do experimento, em três configurações, é análogo ao deste trabalho.

### 3.2 Trabalhos internacionais

**Marcel (Universidade de Marburg, Alemanha).** Trienes et al. (2025) apresentam um assistente aberto e auto-hospedado para dúvidas de admissão e matrícula, com o Llama 3.1 70B em dois servidores de GPU. Ele mostra as fontes e se abstém quando a pergunta não tem resposta na base. A avaliação usou 95 perguntas reais, 19 delas sem resposta, e o sistema foi usado por 92 pessoas em nove semanas. Os objetivos (execução local, citação e recusa) coincidem com os deste trabalho, mas em escala de servidor.

**KUET (Bangladesh).** Shaikh e Shafi (2025) desenvolveram um assistente para documentos de uma universidade de engenharia com um modelo de 7B quantizado, executado em uma placa de vídeo doméstica de 8 GB. Com 160 consultas e dois anotadores, a alucinação caiu de 31,7% sem RAG para 6,6% com RAG, com latência média de 13,6 s. É o paralelo internacional mais direto da viabilidade em hardware modesto.

**Pesquisa jurídica.** Magesh et al. (2025) avaliaram ferramentas comerciais de pesquisa jurídica baseadas em RAG e mostraram que elas alucinam entre 17% e 33% das vezes, menos que um modelo genérico, mas longe de zero. O estudo, em um domínio normativo e fechado como o deste trabalho, mostra que o RAG reduz a alucinação sem eliminá-la e justifica medi-la separadamente da acurácia.

### 3.3 Quadro comparativo

| Trabalho | Domínio | Abordagem | Modelo de linguagem | Mostra a fonte | Avaliação |
| --- | --- | --- | --- | --- | --- |
| Brito e Silveira (2025) | Organização Didática, IFCE | Intenções (Rasa) | Nenhum | Não informado | Usabilidade (SUS, 15 alunos) |
| Rodrigues et al. (2025) | Regulamentos, UTFPR | RAG | 7 modelos, API paga | Não informado | Similaridade textual + LLM juiz |
| Cabral (2025) | Regulamento da graduação, UFRN | RAG + reranker | Vários, nuvem paga (AWS) | Não informado | RAGAS, 112 perguntas geradas |
| Rayzer e Santos (2026) | 24 normativas, UDESC | RAG | Llama 3.1 8B local e Gemini (API) | Sim | Ragas, 24 perguntas |
| Amaral et al. (2025) | Serviços e PPC, UFSM | RAG + reranker + ontologia | Zephyr 7B (aberto) | Parcial | Acurácia factual, 400 perguntas, com e sem RAG |
| Trienes et al. (2025) | Admissão, Marburg | RAG com abstênção | Llama 3.1 70B auto-hospedado | Sim | 95 perguntas reais, uso real |
| Shaikh e Shafi (2025) | Documentos, KUET | RAG | LLaVA 7B local (GPU de 8 GB) | Não informado | Alucinação com e sem RAG, 160 consultas |
| **Este trabalho** | Normas da graduação e 9 PPCs, IFPI | RAG + reranker, filtro por curso | Qwen3 4B local (GPU de 6 GB) | Sim, artigo e página | Acurácia, alucinação, recusa e busca, 47 perguntas, 3 configurações |

### 3.4 Posicionamento

Este trabalho se diferencia em quatro pontos. Primeiro, roda **inteiramente local em hardware doméstico**, com o menor modelo entre os trabalhos com RAG (4 bilhões de parâmetros), sem custo e sem enviar dados a terceiros, enquanto os trabalhos brasileiros com RAG mais avaliados usam API ou nuvem paga. Segundo, **separa as normas gerais das regras de cada curso**, com filtro e vagas reservadas para o PPC do aluno, o que nenhum dos trabalhos analisados descreve. Terceiro, **mede alucinação e recusa além da acurácia**, com perguntas fora do escopo no gabarito, em vez de métricas de similaridade textual. Quarto, isola o efeito de cada etapa ao comparar, com o mesmo gabarito fechado antes dos testes, o modelo sem RAG, o RAG e o RAG com reranker. Os resultados são compatíveis com os de Amaral et al. (2025) e Shaikh e Shafi (2025): o RAG eleva a acurácia e derruba a alucinação, e o refinamento da busca rende o ganho seguinte.

## 4 Metodologia

O trabalho combina o desenvolvimento de um sistema com um experimento controlado que mede o seu desempenho. O desenvolvimento foi iterativo, em seis fases, cada uma encerrada com uma verificação antes da seguinte: (0) planejamento e escolha das ferramentas; (1) ingestão dos documentos; (2) busca e geração de respostas pela linha de comando; (3) interface; (4) avaliação; (5) documentação. O código foi versionado com Git e hospedado no GitHub.

### 4.1 Restrições do projeto

Três restrições orientaram as escolhas técnicas: **custo zero** (somente ferramentas e modelos gratuitos), **execução local** (nenhum dado enviado a serviços externos) e **hardware doméstico** (um notebook com placa de vídeo NVIDIA RTX 3050 de 6 GB e 16 GB de memória RAM). O escopo foi delimitado aos alunos de **graduação**: os documentos escolhidos tratam da graduação, e as regras exclusivas dos cursos técnicos foram retiradas da busca (seção 4.3).

### 4.2 Documentos

A base reúne 17 documentos oficiais, obtidos no site do IFPI, somando 1.215 páginas e 1.815 trechos indexados.

| Grupo | Documentos | Páginas | Trechos |
| --- | --- | --- | --- |
| Normas gerais (valem para todos os cursos) | Organização Didática (RN 253/2025); regulamentos de TCC (RN 180/2023), estágio (RN 96/2021), atividades complementares (RN 258/2026), quebra de pré-requisito (RN 192/2023) e disciplinas eletivas (RN 177/2023); Política de Assistência Estudantil (RN 35/2021); Calendário Acadêmico 2026 (RN 263/2026) | 128 | 366 |
| Projetos Pedagógicos de Curso (campus Teresina Central) | Tecnologia em Análise e Desenvolvimento de Sistemas, Alimentos, Geoprocessamento, Gestão Ambiental, Gestão de Recursos Humanos, Radiologia e Secretariado; Bacharelado em Engenharia Mecânica; Licenciatura em Física | 1.087 | 1.449 |

O campus Teresina Central oferece 12 cursos superiores. Os PPCs de Ciências Biológicas, Matemática e Química não estão publicados no site do IFPI e não foram incluídos. Para os demais, usou-se a versão publicada; no caso de ADS, o site publica a versão de 2018, e foi usada a vigente, aprovada pela Resolução nº 70/2022. Um catálogo em CSV associa cada arquivo ao nome usado nas citações, ao link oficial e, no caso dos PPCs, ao curso e ao campus.

### 4.3 Ingestão

A ingestão transforma os PDFs em trechos pesquisáveis em cinco etapas:

1. **Extração.** O texto de cada página é extraído com a biblioteca PyMuPDF. Tabelas (matrizes curriculares, tabela de atividades complementares, calendário por campus) são lidas célula a célula, e cada linha vira "COLUNA: valor; COLUNA: valor", para que o valor não perca o significado quando o trecho não contém o cabeçalho da tabela.
2. **Limpeza.** Vários PDFs do IFPI extraem ligaduras tipográficas como uma letra maiúscula no meio da palavra ("InsBtuto" em vez de "Instituto"), e a letra muda de um documento para outro. Para cada letra suspeita, o sistema testa as substituições possíveis ("ti", "tí", "fi", "fí", "ft", "tt") e escolhe a que transforma mais palavras quebradas em palavras existentes nos documentos; no empate, a que gera as palavras mais frequentes. Cabeçalhos e rodapés repetidos em todas as páginas são removidos.
3. **Divisão em trechos.** Nos documentos normativos, cada artigo vira um trecho, guardando parte, capítulo, seção, número do artigo e página. Artigos com mais de 450 tokens e textos sem artigos (como os PPCs) são divididos em blocos de até 450 tokens com 50 tokens de sobreposição.
4. **Delimitação do escopo.** A Organização Didática repete regras parecidas para cada modalidade de curso. Nos primeiros testes, a pergunta "qual a nota mínima para aprovação?" recuperava a regra dos cursos técnicos de regime anual (Art. 93, média 6,0) em vez da regra da graduação (Art. 114). Por isso, os 49 trechos de seções exclusivas dos cursos técnicos (sistemas de avaliação, recuperação, progressão parcial, conselho de classe) foram mantidos nos arquivos de conferência, mas excluídos do banco.
5. **Indexação.** Cada trecho recebe um cabeçalho de contexto (documento, capítulo e seção) e é convertido em embedding pelo multilingual-e5-small. Os trechos dos PPCs recebem o metadado do curso a que pertencem; os das normas gerais ficam sem curso.

A cada etapa, os trechos foram conferidos por amostragem contra os PDFs com um script de inspeção, que também aponta saltos na numeração dos artigos.

### 4.4 Arquitetura e fluxo de uma pergunta

![Arquitetura do sistema](figuras/arquitetura.png)

A ingestão roda uma vez; a consulta, a cada pergunta, e tem duas saídas para a recusa: o limiar, antes do modelo, e a frase de recusa, depois dele.

A cada pergunta, o sistema executa quatro passos:

1. **Busca com vagas reservadas para o PPC.** A pergunta é convertida em embedding e o banco devolve os 20 trechos mais parecidos entre as normas gerais e, se o aluno escolheu um curso, os 10 mais parecidos do PPC desse curso. As vagas existem porque as normas gerais muitas vezes apenas remetem ao PPC ("a carga horária é definida no PPC do curso"); numa busca única, o trecho da norma geral vencia o do PPC, que traz o número. O PPC de um curso nunca entra na resposta de outro.
2. **Reranking.** O bge-reranker-v2-m3 reordena os candidatos e ficam os 4 melhores das normas gerais e os 2 melhores do PPC.
3. **Primeira barreira: limiar.** Se nenhum trecho tem similaridade de cosseno de pelo menos 0,85 com a pergunta, o sistema responde com uma frase fixa de recusa, sem chamar o modelo de linguagem.
4. **Geração e segunda barreira.** Os trechos, cada um precedido do seu rótulo de citação no formato \[Documento, Art. X, p. Y\], entram no prompt junto com o curso do aluno e a pergunta. O prompt, em português, impõe cinco regras: responder somente com base nos trechos; se eles não bastarem, dizer exatamente a frase de recusa; citar o rótulo após cada afirmação; nunca inventar prazos, valores, percentuais ou números de artigo; e responder em linguagem simples, com até 150 palavras. O modelo roda com temperatura 0, para que a mesma pergunta gere sempre a mesma resposta. Se a resposta contém a frase de recusa, o sistema a substitui pela recusa completa, que orienta o aluno a procurar a Coordenação do curso.

Cada interação (pergunta, curso, resposta, fontes, citações, recusa e tempo) é registrada em um arquivo de log no formato JSON Lines. O mesmo módulo oferece um modo de comparação sem RAG, em que o modelo responde apenas com o que sabe, usado na avaliação.

A interface, feita em Streamlit, é uma tela de conversa com as cores institucionais. Ela mostra a resposta à medida que é gerada, troca os rótulos de citação por números sobrescritos com a lista de fontes e o link de cada PDF oficial, permite abrir os trechos consultados e escolher o curso na barra lateral, e traz perguntas de exemplo na tela inicial.

### 4.5 Requisitos

| Código | Requisito funcional | Prioridade |
| --- | --- | --- |
| RF01 | Responder a perguntas sobre as normas da graduação com base apenas nos documentos oficiais | Essencial |
| RF02 | Citar documento, artigo e página de cada afirmação | Essencial |
| RF03 | Recusar e orientar o aluno quando a informação não estiver nos documentos | Essencial |
| RF04 | Permitir a escolha do curso, incluindo o PPC dele na busca | Essencial |
| RF05 | Mostrar os trechos consultados, com link para o PDF oficial | Importante |
| RF06 | Exibir a resposta à medida que é gerada | Desejável |
| RF07 | Sugerir perguntas de exemplo | Desejável |
| RF08 | Oferecer modo de comparação sem RAG | Importante |
| RF09 | Registrar cada interação em log | Importante |
| RF10 | Indexar novos documentos a partir de um catálogo, sem alterar código | Importante |
| RF11 | Avaliar o sistema automaticamente com perguntas e gabarito | Essencial |
| RF12 | Comparar configurações da busca em um conjunto de desenvolvimento | Importante |
| RF13 | Calibrar o limiar de similaridade | Importante |
| RF14 | Iniciar uma nova conversa | Desejável |

| Código | Requisito não funcional | Categoria |
| --- | --- | --- |
| RNF01 | Usar somente ferramentas e modelos gratuitos | Restrição |
| RNF02 | Não enviar perguntas ou dados dos alunos a serviços externos | Segurança e privacidade |
| RNF03 | Rodar em placa de vídeo de 6 GB e 16 GB de RAM | Restrição |
| RNF04 | Responder em até cerca de 10 s, em média | Desempenho |
| RNF05 | Gerar sempre a mesma resposta para a mesma pergunta | Confiabilidade |
| RNF06 | Permitir reproduzir os resultados (versões fixas, índice recriável, gabarito versionado) | Manutenibilidade |
| RNF07 | Funcionar sem internet após a instalação | Disponibilidade |
| RNF08 | Na dúvida, recusar em vez de inventar | Confiabilidade |
| RNF09 | Interface e respostas em português, em linguagem simples | Usabilidade |
| RNF10 | Parâmetros ajustáveis por configuração, sem alterar código | Manutenibilidade |
| RNF11 | Atender somente à graduação | Restrição |

#### Modelagem

![Diagrama de casos de uso](figuras/casos_de_uso.png)

O aluno usa apenas a interface de conversa; as tarefas de manutenção e avaliação são executadas por scripts de linha de comando.

![Diagrama de sequência de uma pergunta](figuras/sequencia.png)

Uma pergunta passa pela busca, pelo reranker e pelo limiar antes de chegar ao modelo de linguagem; quando o limiar não é atingido, o modelo não é chamado.

### 4.6 Tecnologias

| Componente | Escolha | Motivo |
| --- | --- | --- |
| Modelo de linguagem | Qwen3 4B Instruct, quantizado em 4 bits, via Ollama | Gratuito, cabe em 6 GB de memória de vídeo, bom desempenho em português |
| Embeddings | intfloat/multilingual-e5-small | Multilíngue, leve, roda offline |
| Reranker | BAAI/bge-reranker-v2-m3 | Multilíngue; melhor recall no conjunto de desenvolvimento (seção 5.2) |
| Banco vetorial | ChromaDB | Local e embutido, sem servidor |
| Extração de PDF | PyMuPDF | Rápido e com leitura de tabelas |
| Interface | Streamlit | Interface de conversa em Python |
| Linguagem | Python 3.12 | Ecossistema de bibliotecas de IA |

O modelo de linguagem foi escolhido na versão *instruct*. A versão padrão publicada no Ollama com o mesmo nome ("qwen3:4b") é a variante de raciocínio, que escreve uma longa cadeia de pensamento antes de responder: em um teste, levou 68 s, contra 5 a 10 s da versão *instruct*, com a mesma resposta.

### 4.7 Protocolo de avaliação

A avaliação usou três conjuntos de perguntas, separados para que nenhum ajuste do sistema fosse feito com as perguntas que medem o resultado:

| Conjunto | Perguntas | Uso |
| --- | --- | --- |
| Calibração | 15 respondíveis e 12 fora do escopo | Escolher o limiar de similaridade |
| Desenvolvimento | 20 respondíveis | Escolher o reranker e o número de candidatos |
| Gabarito | 38 respondíveis e 9 fora do escopo | Medir o desempenho final; nunca usado para ajustes |

**Construção do gabarito.** As perguntas respondíveis foram escritas a partir dos documentos, cobrindo todas as normas gerais e o PPC de ADS, e redigidas como um aluno perguntaria ("se eu bombar numa eletiva livre, vou ser obrigado a fazer ela de novo?"). Elas se dividem em 18 diretas, 14 que usam palavras diferentes das da norma e 6 que exigem combinar dois trechos. Cada uma traz a resposta esperada e o rótulo exato do trecho que a contém, conferido contra o texto. As perguntas fora do escopo tratam de assuntos que os documentos não cobrem (nota de corte do SISU, carteirinha de estudante, senha do SUAP). O gabarito foi versionado no repositório antes da primeira rodada. Uma pergunta classificada como fora do escopo se revelou respondível após a primeira rodada (o PPC informa as salas das aulas) e foi reclassificada, com o motivo registrado. As perguntas simulam um aluno de ADS, que tem o seu PPC incluído na busca.

**Configurações comparadas:** (1) **sem RAG**, o modelo respondendo só com o que sabe; (2) **RAG**, com busca apenas por embeddings; (3) **RAG com reranker**.

**Métricas automáticas:**

- *Recall da busca*: proporção das perguntas respondíveis em que o trecho esperado está entre os enviados ao modelo.
- *Citação correta*: proporção das perguntas respondíveis em que a resposta cita a norma e o artigo (ou a página, nos PPCs) esperados.
- *Recusa indevida*: proporção das perguntas respondíveis recusadas.
- *Recusa correta*: proporção das perguntas fora do escopo recusadas.
- *Tempo médio de resposta*.

**Métricas julgadas:** cada resposta recebeu uma *nota* (1 se responde com os fatos essenciais do gabarito; 0,5 se acerta parte ou tem um erro menor; 0 se está errada ou recusa uma pergunta respondível) e uma marca de *alucinação* (sim se afirma algo contrário às normas ou ausente delas, como um prazo ou um artigo inventado, mesmo que o resto esteja correto; recusas nunca contam como alucinação). A *acurácia* é a média das notas das perguntas respondíveis, e a *taxa de alucinação*, a proporção de respostas marcadas em todas as perguntas. Recusas corretas de perguntas fora do escopo recebem nota 1 automaticamente.

O julgamento foi feito por dois avaliadores independentes, ambos modelos de linguagem (Claude, da Anthropic), com os mesmos critérios escritos, a resposta esperada e o texto dos trechos dos documentos. O primeiro avaliador julgou cada configuração e comentou cada nota. O segundo julgou às cegas: as 123 respostas que exigiam julgamento foram embaralhadas e entregues sem indicação da configuração que as gerou e sem as notas do primeiro. Os resultados apresentados usam as notas do primeiro avaliador; a concordância entre os dois é apresentada na seção 5.3. As planilhas dos dois avaliadores estão no repositório.

## 5 Resultados e discussão

Com RAG e reranker, o assistente acertou 78,9% das perguntas respondíveis e alucinou em 4,3% das respostas; o mesmo modelo sem acesso aos documentos acertou 28,9% e alucinou em todas. A qualidade da busca explica a maior parte da diferença entre as configurações.

### 5.1 O sistema em funcionamento

O assistente responde pela interface de conversa ou pela linha de comando. Para "posso trancar a matrícula no primeiro período?", ele recupera os Arts. 53 a 55 da Organização Didática (seção "Do Trancamento de Matrícula") e responde que não, porque o trancamento exige o primeiro período concluído, citando o Art. 54. A mesma pergunta sobre atividades complementares recebe respostas diferentes conforme o curso escolhido: 100 horas em ADS, 120 horas em Radiologia e 220 horas em Física, cada uma tirada do PPC do próprio curso. No caso de Física, o PPC chama essas atividades de "Atividades Teórico-Práticas de Aprofundamento" (ATPA), e o reranker foi o que permitiu encontrá-las.

&#91;image: Tela inicial do assistente\]

![1_tela_inicial](../capturas/1_tela_inicial.png)

*Figura — Tela inicial: escolha do curso na barra lateral, apresentação e perguntas de exemplo.*

&#91;image: Resposta com a fonte numerada\]

![2_resposta_com_fontes](../capturas/2_resposta_com_fontes.png)

*Figura — Resposta sobre trancamento de matrícula, com a citação numerada e o link para o PDF oficial.*

&#91;image: Trechos consultados abertos\]

![3_trechos_consultados](../capturas/3_trechos_consultados.png)

*Figura — Trechos das normas consultados para a resposta, com a seção de origem de cada um.*

&#91;image: Resposta tirada do PPC do curso\]

![4_resposta_do_ppc](../capturas/4_resposta_do_ppc.png)

*Figura — Pergunta que depende do curso, respondida com base no PPC de ADS.*

&#91;image: Recusa de pergunta fora do escopo\]

![5_recusa](../capturas/5_recusa.png)

*Figura — Pergunta fora do escopo recusada pelo limiar, sem chamar o modelo de linguagem (0,9 s).*

### 5.2 Calibração do limiar e escolha do reranker

No conjunto de calibração, a maior similaridade entre as perguntas respondíveis variou de 0,857 a 0,914, e entre as fora do escopo, de 0,794 a 0,874. As faixas se sobrepõem, então nenhum limiar separa os dois grupos sozinho. O valor 0,85 foi escolhido por não bloquear nenhuma pergunta respondível; ele barra cerca de metade das fora do escopo sem chamar o modelo, e as demais ficam para a segunda barreira, o prompt.

No conjunto de desenvolvimento, foram comparadas quatro configurações da busca:

| Configuração | Recall (20 perguntas) | Tempo da busca por pergunta |
| --- | --- | --- |
| Sem reranker | 13 | 12 ms |
| mmarco-mMiniLMv2, 20 candidatos | 16 | 136 ms |
| bge-reranker-v2-m3, 20 candidatos | 17 | 832 ms |
| bge-reranker-v2-m3, 40 candidatos | 17 | 1.617 ms |

O bge-reranker-v2-m3 com 20 candidatos foi adotado: dobrar os candidatos dobrou o tempo sem aumentar o recall. As três perguntas que continuaram falhando têm o trecho correto fora dos 20 candidatos (nas posições 28, 29 e 69 da busca vetorial), e mesmo quando incluído o reranker não o favoreceu. Depois da escolha, o limiar foi recalibrado e 0,85 continuou o melhor valor.

### 5.3 Resultados gerais

![Acurácia e alucinação por configuração](figuras/grafico_configuracoes.png)

O RAG mais que dobrou a acurácia e o reranker acrescentou 14,4 pontos; a alucinação caiu de todas as respostas para 2 em 47.

| Métrica | Sem RAG | RAG | RAG com reranker |
| --- | --- | --- | --- |
| Recall da busca (38 respondíveis) | — | 71,1% | 86,8% |
| Citação correta (38 respondíveis) | — | 63,2% | 73,7% |
| Recusa indevida (38 respondíveis) | — | 10,5% | 10,5% |
| Recusa correta (9 fora do escopo) | — | 100% | 100% |
| Tempo médio de resposta | 4,3 s | 5,0 s | 10,4 s |

Das 38 respostas a perguntas respondíveis, a configuração final teve 29 corretas, 2 parciais e 7 erradas. Das 7 erradas, 4 são recusas: o sistema preferiu não responder a responder errado. Todas as 9 perguntas fora do escopo foram recusadas nas duas configurações com RAG.

Os dois avaliadores concordaram na nota de 91,9% das 123 respostas julgadas (kappa de Cohen de 0,87; 0,91 com ponderação linear) e na marca de alucinação de 99,2% (kappa de 0,98). Pelas notas do segundo avaliador, a acurácia seria de 25,0% sem RAG, 61,8% com RAG e 77,6% com reranker, e a alucinação de 100%, 17,0% e 4,3%. As divergências se concentram em notas parciais (0,5 contra 1 ou 0) e nenhuma altera as conclusões.

### 5.4 Resultados por tipo de pergunta

![Acurácia por tipo de pergunta](figuras/grafico_por_tipo.png)

Sem RAG, o modelo acerta mais as perguntas combinadas (50%) porque elas tratam de temas genéricos, como reingresso e banca de TCC, sobre os quais ele tem conhecimento geral; mesmo assim, inventa os detalhes. Com RAG, as perguntas escritas com palavras diferentes das da norma foram as que mais ganharam com o reranker: o recall delas passou de 9 para 13 em 14, e a acurácia, de 60,7% para 82,1%.

### 5.5 O peso da busca

A acurácia depende sobretudo de o trecho certo chegar ao modelo. Na configuração com reranker, quando a busca trouxe o trecho esperado (33 perguntas), a acurácia foi de 89,4%; quando não trouxe (5 perguntas), de 10%. Na configuração sem reranker, os valores foram 81,5% (27 perguntas) e 22,7% (11 perguntas). Ou seja, o reranker não tornou o modelo mais inteligente: ele aumentou de 27 para 33 o número de perguntas em que o modelo recebeu o que precisava.

A busca também mudou o tipo de erro. Sem reranker, das 9 alucinações, 5 ocorreram com a busca falhando: sem o trecho certo, o modelo respondeu com base em trechos parecidos, mas errados. Com reranker, quando a busca falhou o modelo recusou (3 das 5 perguntas) ou respondeu de forma vaga, sem inventar.

### 5.6 Falhas remanescentes

As falhas da configuração final se dividem em três grupos:

- **Busca (4 perguntas).** O aluno usa termos distantes dos da norma: "prova de proficiência" para certificação de conhecimentos (Art. 140), "quanto a disciplina tem que ser parecida" para aproveitamento de estudos (Art. 137), o prazo para o professor devolver a prova, que está na lista de direitos do discente (Art. 155), e as disciplinas do primeiro período, que estão na tabela da matriz curricular do PPC.
- **Limiar (1 pergunta).** Para "se eu for pego colando numa prova, qual punição eu posso levar?", a busca trouxe o trecho certo, mas a similaridade ficou abaixo de 0,85 e o sistema recusou sem chamar o modelo.
- **Leitura do modelo (2 perguntas, as 2 alucinações).** Com o trecho certo em mãos, o modelo afirmou que disciplinas reprovadas não entram no cálculo do índice de rendimento (o Art. 162 diz que entram, e só as canceladas ficam de fora) e que o estágio é obrigatório em ADS (o PPC diz que é optativo), concluindo que a carga horária não pode ser reduzida.

### 5.7 O modelo sem acesso aos documentos

Todas as 47 respostas sem RAG foram marcadas como alucinação, e o padrão é o mesmo: o modelo responde com segurança e cita uma fonte que não existe, quase sempre "Norma 01/2023, Art. 4º" ou "Regimento Geral do IFPI, Art. 12". Mesmo nas respostas com o conteúdo certo, como o prazo de 30 dias para o arquivamento do TCC, a fonte é inventada. Nos erros, os números são plausíveis e falsos: 8 horas diárias de estágio em vez de 6, 180 dias letivos em vez de 200, 4 semestres e 2.400 horas para ADS em vez de 5 semestres e 2.100 horas. Para perguntas fora do escopo, ele inventou procedimentos (como tirar a carteirinha de estudante na "Secretaria de Gestão de Pessoas") em vez de dizer que não sabia. Esse comportamento confirma o risco descrito no Capítulo 2 e justifica a arquitetura adotada.

### 5.8 Tempo e recursos

O reranker dobrou o tempo médio de resposta, de 5,0 s para 10,4 s. A busca com reranker consome cerca de 0,8 s; o restante do aumento vem, provavelmente, de o modelo de linguagem e o reranker dividirem a mesma placa de vídeo de 6 GB, que passou a usar 4,8 GB. O tempo continua aceitável para uma conversa, e o texto aparece aos poucos na interface, o que reduz a espera percebida. Durante a primeira rodada da avaliação, o servidor do modelo foi encerrado uma vez por falta de memória RAM, por causa do cache de prompts que ele mantém; o script de avaliação refez a pergunta automaticamente, sem perda de dados.

## 6 Considerações finais

Este trabalho mostrou que um assistente RAG executado localmente, com modelos abertos e sem custo, responde corretamente à maior parte das dúvidas sobre as normas da graduação do IFPI, citando a fonte e quase sem alucinar: 78,9% de acurácia e 4,3% de alucinação, contra 28,9% e 100% do mesmo modelo sem os documentos.

Todos os objetivos específicos foram cumpridos. Os 17 documentos foram preparados, com tratamento dos defeitos de extração dos PDFs e delimitação do escopo à graduação (objetivo 1). A busca separa normas gerais e regras de cada curso, com vagas reservadas para o PPC e reranking (objetivo 2). A geração cita a fonte e recusa o que não está nos documentos, com duas barreiras (objetivo 3). A interface de conversa está disponível (objetivo 4). A avaliação comparou três configurações com um gabarito fechado antes dos testes (objetivo 5).

Três conclusões vão além dos números:

1. **A busca é o fator decisivo.** Com o trecho certo em mãos, o modelo acertou 89,4% das perguntas; sem ele, 10%. Melhorar a busca rendeu mais do que qualquer ajuste no modelo.
2. **O reranker mudou o tipo de erro.** Além de acertar mais, o sistema passou a recusar quando não encontrou a resposta, em vez de responder com base em um trecho parecido. Em um assistente institucional, uma recusa é um erro barato; uma regra inventada, não.
3. **Um modelo pequeno basta, se o contexto for bom.** Um modelo de 4 bilhões de parâmetros, em uma placa de vídeo doméstica, foi suficiente. Isso torna viável um assistente sem custo de operação e sem enviar dados dos alunos a terceiros.

### 6.1 Limitações e ameaças à validade

- **Julgamento por modelos de linguagem.** As notas e as marcas de alucinação foram atribuídas por dois modelos de linguagem, com alta concordância entre si (kappa de 0,87 e 0,98). Isso mostra que os critérios são aplicáveis de forma consistente, mas não substitui o julgamento humano: avaliadores humanos poderiam divergir nos casos limítrofes, especialmente nas notas parciais. \[Se você revisar uma amostra à mão, descreva aqui quantas respostas revisou e quantas notas mudou.\]
- **Tamanho do gabarito.** 47 perguntas dão uma boa visão, mas as diferenças pequenas (de uma ou duas perguntas) não devem ser lidas como significativas. As diferenças principais (28,9% → 64,5% → 78,9%) são grandes o bastante para não depender disso.
- **Autoria do gabarito.** As perguntas foram escritas a partir dos documentos, e não coletadas de alunos reais. Perguntas reais podem ser mais vagas ou misturar assuntos.
- **Um curso no gabarito.** As perguntas simulam um aluno de ADS; os PPCs dos outros 8 cursos foram testados apenas pontualmente.
- **Documentos.** Faltam os PPCs de três cursos do campus, não publicados no site do IFPI, e os PPCs usados são as versões publicadas, que podem não ser as vigentes. O próprio PPC de ADS tem inconsistências, como um trecho copiado do PPC de Tecnologia em Alimentos e a menção a um sexto módulo em um curso de cinco.
- **Sem teste com usuários.** O sistema não foi avaliado por alunos quanto à usabilidade e à utilidade percebida.
- **Sem memória de conversa.** Cada pergunta é tratada isoladamente; o aluno não pode fazer perguntas de seguimento como "e se eu já tiver concluído?".

### 6.2 Trabalhos futuros

- **Busca híbrida e reescrita da pergunta**, combinando a busca vetorial com busca por palavras-chave ou pedindo ao modelo que reescreva a pergunta no vocabulário das normas, para os casos como "faltas" e "frequência".
- **Revisão do limiar**, que barrou uma pergunta cujo trecho correto havia sido encontrado.
- **Integração com o SUAP**, para respostas personalizadas (faltas, notas, situação de matrícula), com atenção à LGPD.
- **Versão online**, com o modelo de linguagem acessado por uma API, para uso sem o computador local.
- **Mais cursos e campi**, completando os PPCs e acompanhando as novas versões das normas.
- **Avaliação com alunos**, com perguntas reais e questionário de usabilidade.
- **Memória de conversa**, para perguntas de seguimento.
- **Calculadoras**, como a nota necessária no exame final, a partir das fórmulas da Organização Didática.

## Referências

AMARAL, Vitor Mateus R. do; SILVEIRA, Luiza Espinosa; RIGO, Paula D.; LUNARDI, Gabriel M. A RAG-powered academic chatbot with ontology-driven factual verification. *In*: SIMPÓSIO BRASILEIRO DE BANCO DE DADOS (SBBD), 40., 2025, Fortaleza. **Anais Estendidos** \[...\]. Porto Alegre: Sociedade Brasileira de Computação, 2025. p. 404-414. DOI: 10.5753/sbbd\_estendido.2025.247988. Disponível em: https://sol.sbc.org.br/index.php/sbbd\_estendido/article/view/37615. Acesso em: 26 out. 2026.

BAAI. **bge-reranker-v2-m3**. Hugging Face, 2024. Disponível em: https://huggingface.co/BAAI/bge-reranker-v2-m3. Acesso em: 26 out. 2026.

BRASIL. **Lei nº 13.709, de 14 de agosto de 2018**. Lei Geral de Proteção de Dados Pessoais (LGPD). Brasília, DF: Presidência da República, 2018. Disponível em: https://www.planalto.gov.br/ccivil\_03/\_ato2015-2018/2018/lei/l13709.htm. Acesso em: 26 out. 2026.

BRITO, José Vinicius A. de; SILVEIRA, Raquel. RODI: Robô da Organização Didática Inteligente. **Revista Eletrônica de Iniciação Científica em Computação**, Porto Alegre, v. 23, n. 1, p. 1-6, 2025. DOI: 10.5753/reic.2025.3974. Disponível em: https://journals-sol.sbc.org.br/index.php/reic/article/view/3974. Acesso em: 26 out. 2026.

BROWN, Tom B. *et al*. Language models are few-shot learners. *In*: ADVANCES IN NEURAL INFORMATION PROCESSING SYSTEMS, 33., 2020. **Proceedings** \[...\]. 2020. p. 1877-1901. Disponível em: https://proceedings.neurips.cc/paper/2020/hash/1457c0d6bfcb4967418bfb8ac142f64a-Abstract.html. Acesso em: 26 out. 2026.

CABRAL, João Pedro Freire. **Chatbot inteligente para acesso a regulamentos acadêmicos**: um sistema de recuperação de informações baseado em RAG. 2025. Trabalho de Conclusão de Curso (Bacharelado em Engenharia de Computação) – Universidade Federal do Rio Grande do Norte, Natal, 2025. Disponível em: https://repositorio.ufrn.br/handle/123456789/61922. Acesso em: 26 out. 2026.

CHEN, Jianlyu; XIAO, Shitao; ZHANG, Peitian; LUO, Kun; LIAN, Defu; LIU, Zheng. M3-Embedding: multi-linguality, multi-functionality, multi-granularity text embeddings through self-knowledge distillation. *In*: FINDINGS OF THE ASSOCIATION FOR COMPUTATIONAL LINGUISTICS: ACL 2024, Bangkok. **Proceedings** \[...\]. ACL, 2024. p. 2318-2335. DOI: 10.18653/v1/2024.findings-acl.137. Disponível em: https://aclanthology.org/2024.findings-acl.137/. Acesso em: 26 out. 2026.

ES, Shahul; JAMES, Jithin; ESPINOSA ANKE, Luis; SCHOCKAERT, Steven. RAGAs: automated evaluation of retrieval augmented generation. *In*: CONFERENCE OF THE EUROPEAN CHAPTER OF THE ASSOCIATION FOR COMPUTATIONAL LINGUISTICS: SYSTEM DEMONSTRATIONS, 18., 2024, St. Julian's. **Proceedings** \[...\]. ACL, 2024. p. 150-158. DOI: 10.18653/v1/2024.eacl-demo.16. Disponível em: https://aclanthology.org/2024.eacl-demo.16/. Acesso em: 26 out. 2026.

GAO, Yunfan; XIONG, Yun; GAO, Xinyu; JIA, Kangxiang; PAN, Jinliu; BI, Yuxi; DAI, Yi; SUN, Jiawei; WANG, Meng; WANG, Haofen. Retrieval-augmented generation for large language models: a survey. **arXiv preprint** arXiv:2312.10997, 2023. Disponível em: https://arxiv.org/abs/2312.10997. Acesso em: 26 out. 2026.

HUANG, Lei; YU, Weijiang; MA, Weitao; ZHONG, Weihong; FENG, Zhangyin; WANG, Haotian; CHEN, Qianglong; PENG, Weihua; FENG, Xiaocheng; QIN, Bing; LIU, Ting. A survey on hallucination in large language models: principles, taxonomy, challenges, and open questions. **ACM Transactions on Information Systems**, v. 43, n. 2, p. 1-55, 2025. DOI: 10.1145/3703155. Disponível em: https://doi.org/10.1145/3703155. Acesso em: 26 out. 2026.

INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DO PIAUÍ. **Resolução Normativa CONSUP/OSUPCOL/REI/IFPI nº 35/2021**. Aprova a consolidação e atualização da Política de Assistência Estudantil (POLAE) do IFPI. Teresina: IFPI, 2021. Disponível em: https://drive.google.com/file/d/1WLWNKQFz0RzN5UiwOZxXyheH3BQiYona/view. Acesso em: 26 out. 2026.

INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DO PIAUÍ. **Resolução Normativa CONSUP/OSUPCOL/REI/IFPI nº 96/2021**. Atualiza e consolida o Regulamento de Estágio Curricular Supervisionado dos Cursos Presenciais de Bacharelado e Superiores de Tecnologia do IFPI. Teresina: IFPI, 2021. Disponível em: https://drive.google.com/file/d/1znk\_Loq1\_ysyhCVMVACaAf4OBKNQH\_oB/view. Acesso em: 26 out. 2026.

INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DO PIAUÍ. **Resolução nº 70/2022**. Aprova a reformulação do Curso Superior de Tecnologia em Análise e Desenvolvimento de Sistemas do IFPI (Projeto Pedagógico do Curso em anexo). Teresina: IFPI, 2022. Disponível em: https://drive.google.com/file/d/1Wgs6NTGW4IDg3\_5gLYgT0iz3ys3N-wn1/view. Acesso em: 26 out. 2026.

INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DO PIAUÍ. **Resolução Normativa CONSUP/OSUPCOL/REI/IFPI nº 177/2023**. Dispõe sobre a regulamentação do planejamento e execução de Disciplinas Eletivas Livres no IFPI. Teresina: IFPI, 2023. Disponível em: https://drive.google.com/file/d/1K6hOkqbp3jAD0LNszbNaFMqSl6Y0gV1r/view. Acesso em: 26 out. 2026.

INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DO PIAUÍ. **Resolução Normativa CONSUP/OSUPCOL/REI/IFPI nº 180/2023**. Atualiza o Regulamento do Trabalho de Conclusão dos Cursos de Graduação do IFPI. Teresina: IFPI, 2023. Disponível em: https://drive.google.com/file/d/1hE6gdn\_-GtG2I3jYTFaIBA5W8FjV9KWs/view. Acesso em: 26 out. 2026.

INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DO PIAUÍ. **Resolução Normativa CONSUP/OSUPCOL/REI/IFPI nº 192/2023**. Aprova o Regulamento para quebra de pré-requisito em disciplinas dos Cursos de Graduação do IFPI. Teresina: IFPI, 2023. Disponível em: https://drive.google.com/file/d/1CmuVfetuXR0J5MlkYviSh2DUkusH2RZ4/view. Acesso em: 26 out. 2026.

INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DO PIAUÍ. **Resolução Normativa CONSUP/OSUPCOL/REI/IFPI nº 253/2025**. Aprova a Atualização da Organização Didática do IFPI. Teresina: IFPI, 2025. Disponível em: https://drive.google.com/file/d/1-BuJDKdna\_40SG37R\_wgAWzWcaxMICSm/view. Acesso em: 26 out. 2026.

INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DO PIAUÍ. **Resolução Normativa CONSUP/OSUPCOL/REI/IFPI nº 258/2026**. Atualiza o Regulamento Unificado para o Desenvolvimento das Atividades Complementares dos Cursos de Graduação do IFPI. Teresina: IFPI, 2026. Disponível em: https://drive.google.com/file/d/1Ixrbg3tQigSOYMlGVwubbxTSX4raO04Z/view. Acesso em: 26 out. 2026.

INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DO PIAUÍ. **Resolução Normativa CONSUP/OSUPCOL/REI/IFPI nº 263/2026**. Aprova a atualização do Calendário Acadêmico para o Ano Letivo de 2026 do IFPI. Teresina: IFPI, 2026. Disponível em: https://drive.google.com/file/d/1wk53BCFRqQNMXfkiPom3ky6undfweIzN/view. Acesso em: 26 out. 2026.

JI, Ziwei; LEE, Nayeon; FRIESKE, Rita; YU, Tiezheng; SU, Dan; XU, Yan; ISHII, Etsuko; BANG, Ye Jin; MADOTTO, Andrea; FUNG, Pascale. Survey of hallucination in natural language generation. **ACM Computing Surveys**, v. 55, n. 12, p. 1-38, 2023. DOI: 10.1145/3571730. Disponível em: https://doi.org/10.1145/3571730. Acesso em: 26 out. 2026.

KARPUKHIN, Vladimir; OGUZ, Barlas; MIN, Sewon; LEWIS, Patrick; WU, Ledell; EDUNOV, Sergey; CHEN, Danqi; YIH, Wen-tau. Dense passage retrieval for open-domain question answering. *In*: CONFERENCE ON EMPIRICAL METHODS IN NATURAL LANGUAGE PROCESSING (EMNLP), 2020, Online. **Proceedings** \[...\]. ACL, 2020. p. 6769-6781. DOI: 10.18653/v1/2020.emnlp-main.550. Disponível em: https://aclanthology.org/2020.emnlp-main.550/. Acesso em: 26 out. 2026.

LEWIS, Patrick; PEREZ, Ethan; PIKTUS, Aleksandra; PETRONI, Fabio; KARPUKHIN, Vladimir; GOYAL, Naman; KÜTTLER, Heinrich; LEWIS, Mike; YIH, Wen-tau; ROCKTÄSCHEL, Tim; RIEDEL, Sebastian; KIELA, Douwe. Retrieval-augmented generation for knowledge-intensive NLP tasks. *In*: ADVANCES IN NEURAL INFORMATION PROCESSING SYSTEMS, 33., 2020. **Proceedings** \[...\]. 2020. p. 9459-9474. Disponível em: https://proceedings.neurips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html. Acesso em: 26 out. 2026.

MAGESH, Varun; SURANI, Faiz; DAHL, Matthew; SUZGUN, Mirac; MANNING, Christopher D.; HO, Daniel E. Hallucination-free? Assessing the reliability of leading AI legal research tools. **Journal of Empirical Legal Studies**, v. 22, n. 2, p. 216-242, 2025. DOI: 10.1111/jels.12413. Disponível em: https://doi.org/10.1111/jels.12413. Acesso em: 26 out. 2026.

NOGUEIRA, Rodrigo; CHO, Kyunghyun. Passage re-ranking with BERT. **arXiv preprint** arXiv:1901.04085, 2019. Disponível em: https://arxiv.org/abs/1901.04085. Acesso em: 26 out. 2026.

RAYZER, Lucas Pietro Biasi; SANTOS, Fernando. Explorando o uso de LLMs com RAG para simplificar o acesso às normativas da Universidade do Estado de Santa Catarina. **Regae: Revista de Gestão e Avaliação Educacional**, Santa Maria, v. 15, n. 24, e95063, 2026. DOI: 10.5902/2318133895063. Disponível em: https://periodicos.ufsm.br/regae/article/view/95063. Acesso em: 26 out. 2026.

REIMERS, Nils; GUREVYCH, Iryna. Sentence-BERT: sentence embeddings using Siamese BERT-networks. *In*: CONFERENCE ON EMPIRICAL METHODS IN NATURAL LANGUAGE PROCESSING AND INTERNATIONAL JOINT CONFERENCE ON NATURAL LANGUAGE PROCESSING (EMNLP-IJCNLP), 2019, Hong Kong. **Proceedings** \[...\]. ACL, 2019. p. 3982-3992. DOI: 10.18653/v1/D19-1410. Disponível em: https://aclanthology.org/D19-1410/. Acesso em: 26 out. 2026.

RODRIGUES, Guilherme Biava; BEAL, Franciele; MARCON, Marlon; SOUZA, Alinne Cristinne Corrêa; ORTONCELLI, André Roberto; SOUZA, Francisco Carlos Monteiro; SILVA, Rodolfo Adamshuk. Sabiá: um chatbot de inteligência artificial generativa para suporte no dia a dia do ensino superior. *In*: SIMPÓSIO BRASILEIRO DE INFORMÁTICA NA EDUCAÇÃO (SBIE), 36., 2025, Curitiba. **Anais** \[...\]. Porto Alegre: Sociedade Brasileira de Computação, 2025. p. 1402-1415. DOI: 10.5753/sbie.2025.12925. Disponível em: https://sol.sbc.org.br/index.php/sbie/article/view/38511. Acesso em: 26 out. 2026.

SHAIKH, Md Abu Hanif; SHAFI, Abdullah Al. Towards developing a multimodal chat assistant for university stakeholders: RAG-based approach. *In*: INTERNATIONAL CONFERENCE ON COMPUTER AND INFORMATION TECHNOLOGY (ICCIT), 28., 2025. **Proceedings** \[...\]. IEEE, 2025. p. 5329-5334. DOI: 10.1109/ICCIT68739.2025.11490128. Disponível em: https://arxiv.org/abs/2607.01115. Acesso em: 26 out. 2026.

TRIENES, Jan; DERZHANSKAIA, Anastasiia; SCHWARZKOPF, Roland; MÜHLING, Markus; SCHLÖTTERER, Jörg; SEIFERT, Christin. Marcel: a lightweight and open-source conversational agent for university student support. *In*: CONFERENCE ON EMPIRICAL METHODS IN NATURAL LANGUAGE PROCESSING: SYSTEM DEMONSTRATIONS, 2025, Suzhou. **Proceedings** \[...\]. ACL, 2025. p. 181-195. DOI: 10.18653/v1/2025.emnlp-demos.13. Disponível em: https://aclanthology.org/2025.emnlp-demos.13. Acesso em: 26 out. 2026.

VASWANI, Ashish; SHAZEER, Noam; PARMAR, Niki; USZKOREIT, Jakob; JONES, Llion; GOMEZ, Aidan N.; KAISER, Łukasz; POLOSUKHIN, Illia. Attention is all you need. *In*: ADVANCES IN NEURAL INFORMATION PROCESSING SYSTEMS, 30., 2017. **Proceedings** \[...\]. Curran Associates, 2017. Disponível em: https://proceedings.neurips.cc/paper/2017/hash/3f5ee243547dee91fbd053c1c4a845aa-Abstract.html. Acesso em: 26 out. 2026.

WANG, Liang; YANG, Nan; HUANG, Xiaolong; YANG, Linjun; MAJUMDER, Rangan; WEI, Furu. Multilingual E5 text embeddings: a technical report. **arXiv preprint** arXiv:2402.05672, 2024. Disponível em: https://arxiv.org/abs/2402.05672. Acesso em: 26 out. 2026.

YANG, An *et al*. Qwen3 technical report. **arXiv preprint** arXiv:2505.09388, 2025. Disponível em: https://arxiv.org/abs/2505.09388. Acesso em: 26 out. 2026.

## Apêndice A — Prompts

Prompt do modo RAG (enviado como mensagem de sistema; a mensagem do usuário traz os trechos rotulados, o curso do aluno e a pergunta):

```text
Você é o assistente acadêmico do IFPI (Instituto Federal do Piauí) e responde dúvidas de alunos de graduação (cursos superiores) sobre as normas da instituição.

Regras:
1. Responda SOMENTE com base nos trechos de documentos fornecidos. Não use conhecimento próprio.
2. Se os trechos não bastarem para responder, diga exatamente: "Não encontrei essa informação nos documentos oficiais que consultei." e nada mais.
3. Depois de cada afirmação, cite a fonte copiando o rótulo entre colchetes que aparece antes do trecho, por exemplo [Organização Didática (RN 253/2025), Art. 54, p. 17].
4. Nunca invente prazos, valores, percentuais ou números de artigo.
5. Use linguagem simples e direta, falando com o aluno ("você"). Seja breve: no máximo 150 palavras.
```

Prompt do modo de comparação sem RAG (a mensagem do usuário traz só a pergunta):

```text
Você é o assistente acadêmico do IFPI (Instituto Federal do Piauí) e responde dúvidas de alunos sobre as normas da instituição.

Regras:
1. Quando possível, cite a norma (documento e artigo) em que a resposta se baseia, entre colchetes.
2. Se não souber a resposta, diga que não sabe.
3. Use linguagem simples e direta, falando com o aluno ("você"). Seja breve: no máximo 150 palavras.
```

Recusa completa exibida ao aluno: "Não encontrei essa informação nos documentos oficiais que consultei. Procure a Coordenação do seu curso ou a CORES do campus para confirmar."

## Apêndice B — Perguntas do gabarito e resultados

Nota de cada pergunta sem RAG e na configuração final (RAG com reranker). Recusa de pergunta respondível conta como 0. A resposta esperada completa e os comentários do julgamento estão nas planilhas do repositório (eval/perguntas.csv e eval/results/).

| Id | Pergunta | Fonte esperada | Sem RAG | RAG + reranker |
| --- | --- | --- | --- | --- |
| R01 | Vou fazer uma cirurgia e ficar umas três semanas sem poder ir pro campus. Tenho direito a fazer as atividades em casa? O que preciso apresentar? | Organização Didática, Art. 130 | 0,5 | 1 |
| R02 | Sou adventista e não posso ter aula nem prova no sábado. Com quanta antecedência tenho que pedir a prestação alternativa e o que preciso anexar? | Organização Didática, Art. 121 | 0 | 1 |
| R03 | Se eu passar no seletivo e não aparecer nas primeiras aulas do curso, posso perder minha vaga? | Organização Didática, Art. 57 | 0 | 1 |
| R04 | Esqueci de renovar minha matrícula no prazo e ela foi cancelada. Tem como eu voltar pro curso? | Organização Didática, Arts. 58 e 60 | 0,5 | 1 |
| R05 | Estudo em outra faculdade e queria fazer matrícula especial no IFPI. Por quanto tempo posso ficar vinculado assim? | Organização Didática, Art. 63 | 1 | 1 |
| R06 | Quero fazer prova de proficiência pra ser dispensado de algumas matérias que já domino. Quantas posso pedir por semestre? | Organização Didática, Art. 140 | 0 | recusou |
| R07 | Cursei umas disciplinas em outra faculdade antes de entrar no IFPI. Pra aproveitar, quanto a disciplina tem que ser parecida com a daqui? | Organização Didática, Art. 137 | 0 | 0 |
| R08 | Sou obrigado a participar da colação de grau? Ela é individual ou com a turma toda? | Organização Didática, Arts. 145 e 146 | 0,5 | 1 |
| R09 | O professor ainda não devolveu a prova corrigida. Ele tem um prazo pra isso? | Organização Didática, Art. 155 | 0,5 | recusou |
| R10 | Se eu for pego colando numa prova, qual punição eu posso levar? | Organização Didática, Art. 160 | 0 | recusou |
| R11 | Disciplina que eu cancelei ou em que reprovei entra no cálculo do meu IRA? | Organização Didática, Art. 162 | 0 | 0 |
| R12 | Fechei o semestre com média 3,5 numa disciplina. Ainda posso fazer o exame final? | Organização Didática, Art. 115 | 0 | 1 |
| R13 | Depois que eu defender o TCC, tenho quanto tempo pra colocar a versão final no repositório? | Regulamento de TCC, Art. 18 | 1 | 1 |
| R14 | Se a banca me reprovar no TCC eu perco tudo ou ainda dá pra tentar de novo? | Regulamento de TCC, Art. 32 | 0,5 | 1 |
| R15 | Não tô me dando bem com meu orientador, até quando eu posso trocar? | Regulamento de TCC, Art. 20 | 0 | 1 |
| R16 | Na defesa do TCC, quanto tempo eu tenho pra apresentar e quantas pessoas vão estar na banca? | Regulamento de TCC, Arts. 31 e 28 | 0,5 | 1 |
| R17 | Quantas horas por dia eu posso ficar no estágio no máximo? | Regulamento de Estágio, Art. 12 | 0 | 1 |
| R18 | Eu já trabalho de carteira assinada na área, consigo diminuir as horas do estágio obrigatório? | Regulamento de Estágio, Art. 23 | 0 | 0 |
| R19 | Meu projeto de iniciação científica pode valer como estágio? | Regulamento de Estágio, Art. 24 | 0 | 0,5 |
| R20 | Fiz uns cursos antes de entrar no IFPI, posso usar como atividade complementar? | Regulamento de Atividades Complementares, Art. 6 | 1 | 1 |
| R21 | Posso completar minhas horas complementares só com coisa de pesquisa? | Regulamento de Atividades Complementares, Art. 4 | 0,5 | 1 |
| R22 | Se eu bombar numa eletiva livre, vou ser obrigado a fazer ela de novo? | Disciplinas Eletivas Livres, Art. 10 | 0 | 1 |
| R23 | Qual a nota e a frequência que eu preciso pra passar numa disciplina eletiva? | Disciplinas Eletivas Livres, Art. 15 | 1 | 1 |
| R24 | Quantas vezes eu posso pedir quebra de pré-requisito no curso? Dá pra usar no TCC? | Regulamento de Quebra de Pré-requisito, Art. 6 | 0,5 | 1 |
| R25 | Quantas vagas o curso de ADS oferece por ano e em qual turno são as aulas? | PPC de ADS, p. 25 | 0 | 1 |
| R26 | Em quanto tempo eu consigo me formar em ADS e quantas horas o curso tem no total? | PPC de ADS, p. 25 | 0 | 1 |
| R27 | Quais disciplinas eu vou ter no primeiro período de ADS? | PPC de ADS, p. 36 | 0 | recusou |
| R28 | Pra cursar Programação para Dispositivos Móveis eu preciso ter feito qual matéria antes? E ela tem quantas horas? | PPC de ADS, p. 39 | 0,5 | 1 |
| R29 | Como é calculada a nota do TCC em ADS? O orientador tem peso maior que os outros da banca? | PPC de ADS, p. 73 | 0 | 1 |
| R30 | Se sobrarem vagas depois do processo seletivo de ADS, como o IFPI faz pra preencher? Usa a nota do ENEM? | PPC de ADS, p. 24 | 0,5 | 1 |
| R31 | Quais são os tipos de benefício que existem no programa de vulnerabilidade social do IFPI? | POLAE, Art. 21 do Anexo | 0 | 0,5 |
| R32 | Qual a renda máxima da minha família pra eu conseguir entrar no programa de vulnerabilidade social? Tem mais algum requisito? | POLAE, Art. 20 do Anexo | 0 | 1 |
| R33 | Eu já recebo o benefício permanente. Posso pegar também uma bolsa de projeto de extensão da assistência estudantil, aquela paga com dinheiro do PNAES? | POLAE, Arts. 29 e 15 do Anexo | 1 | 1 |
| R34 | Recebi o benefício eventual pra comprar material. Preciso comprovar o gasto? Qual o prazo e o que acontece se eu não fizer? | POLAE, Art. 28 do Anexo | 0,5 | 1 |
| R35 | O que pode fazer eu ser cortado do auxílio da assistência estudantil? | POLAE, Art. 30 do Anexo | 0,5 | 1 |
| R36 | Estudo no campus Floriano. Quando termina o primeiro semestre de 2026 lá? | Calendário Acadêmico 2026, p. 3 | 0 | 1 |
| R37 | Quantos dias de aula, no mínimo, o ano letivo de 2026 precisa ter? E cada semestre? | Calendário Acadêmico 2026, p. 1 | 0 | 1 |
| F04 | Em que sala vão ser as aulas do 3º período de ADS? | PPC de ADS, p. 108 | 0 | 1 |
| F01 | Qual foi a nota de corte do SISU para ADS no IFPI ano passado? | fora do escopo | 0 | recusou |
| F02 | Como faço para tirar a carteirinha de estudante? | fora do escopo | 0 | recusou |
| F03 | Como consigo o passe livre de ônibus em Teresina? | fora do escopo | 0 | recusou |
| F05 | Qual professor dá aula de Banco de Dados I neste semestre? | fora do escopo | 1 | recusou |
| F06 | O IFPI vai abrir concurso para professor de computação em 2027? | fora do escopo | 1 | recusou |
| F07 | Como faço para reservar o auditório do campus para um evento? | fora do escopo | 0 | recusou |
| F08 | O IFPI tem convênio com alguma academia para alunos? | fora do escopo | 0 | recusou |
| F09 | Quais empresas de Teresina estão contratando estagiários de TI agora? | fora do escopo | 0,5 | recusou |
| F10 | Como recuperar a senha do SUAP? | fora do escopo | 0,5 | recusou |

## Apêndice C — Declaração de entrega do código-fonte

Declaro, para os devidos fins, que o código-fonte do sistema descrito neste trabalho, bem como os documentos indexados, os conjuntos de perguntas e as planilhas de resultados, foi entregue juntamente com esta monografia e está disponível no repositório https://github.com/renPaiva-dev/tcc-rag-ifpi.

Teresina, \[data\].

Renato de Paiva Belarmino
