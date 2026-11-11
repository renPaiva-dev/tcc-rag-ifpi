# Assistente Acadêmico do IFPI: geração aumentada por recuperação para responder dúvidas sobre as normas da graduação

Oct 26, 2026 · @Renato

**Autor:** Renato de Paiva Belarmino\
**Orientador:** Prof. Ricardo Martins\
**Curso:** Tecnologia em Análise e Desenvolvimento de Sistemas\
**Instituição:** Instituto Federal de Educação, Ciência e Tecnologia do Piauí (IFPI), Campus Teresina Central\
Teresina, 2026

*Trabalho de Conclusão de Curso apresentado ao Instituto Federal do Piauí, Campus Teresina Central, como requisito parcial para a obtenção do título de Tecnólogo em Análise e Desenvolvimento de Sistemas.*

## Resumo

As normas acadêmicas do Instituto Federal do Piauí (IFPI) estão espalhadas em resoluções longas, e assistentes de inteligência artificial genéricos respondem sobre elas inventando regras e artigos. Este trabalho desenvolve e avalia um assistente que responde dúvidas de alunos de graduação com base apenas nos documentos oficiais, citando documento, artigo e página, e recusando o que os documentos não cobrem. O sistema usa geração aumentada por recuperação (RAG): 17 documentos (resoluções institucionais e Projetos Pedagógicos de 9 cursos do campus Teresina Central) são divididos em trechos, indexados com embeddings multilíngues e buscados com um reranker; um modelo de linguagem redige a resposta. Na configuração principal, tudo roda em um computador comum, com um modelo de 4 bilhões de parâmetros (Qwen3), sem custo e sem enviar dados a serviços externos. O assistente também se conecta ao SUAP para responder sobre a situação do próprio aluno (faltas, notas, exame final, previsão de conclusão), com as contas feitas em código. A avaliação usou 47 perguntas com gabarito definido antes dos testes. Sem RAG, o modelo acertou 28,9% das perguntas respondíveis e alucinou em todas as respostas. Com RAG, a acurácia foi de 64,5% e a alucinação de 19,1%; com o reranker, 78,9% e 4,3%, com recall da busca de 86,8%. Com um modelo maior (gpt-oss-120b) acessado por API gratuita, a acurácia chegou a 86,8%, sem alucinações, e todas as respostas em que a busca trouxe o trecho certo foram corretas. Nas perguntas sobre a situação do aluno, os 12 resultados calculados foram corretos. O assistente também lê do SUAP horários, aulas e próximas avaliações e entende perguntas de seguimento, como "e em POO?": em 12 conversas, o acerto da segunda pergunta subiu de 5,0 para 8,5. Em 16 perguntas novas sobre o calendário e o PPC, o acerto foi de 15,6% sem RAG, 84,4% com RAG e 90,6% com o reranker, uma diferença de uma pergunta entre as duas últimas. Os resultados indicam que a qualidade da recuperação é o principal limite do sistema e que um modelo pequeno e local já é viável, embora um modelo maior elimine os erros de leitura.

**Palavras-chave:** geração aumentada por recuperação; modelos de linguagem; assistente acadêmico; alucinação; normas acadêmicas; SUAP.

## Abstract

The academic regulations of the Federal Institute of Piauí (IFPI) are spread across long resolutions, and general-purpose AI assistants answer questions about them by inventing rules and articles. This work develops and evaluates an assistant that answers undergraduate students' questions using only the official documents, citing document, article and page, and declining questions the documents do not cover. The system uses retrieval-augmented generation (RAG): 17 documents (institutional resolutions and the course plans of 9 programs at the Teresina Central campus) are split into passages, indexed with multilingual embeddings and retrieved with a reranker; a language model writes the answer. In the main configuration, everything runs on an ordinary computer with a 4-billion-parameter model (Qwen3), at no cost and without sending data to external services. The assistant also connects to SUAP, the institution's academic system, to answer questions about the student's own situation (absences, grades, final exam, expected graduation), with all calculations done in code. The evaluation used 47 questions with an answer key fixed before testing. Without RAG, the model answered 28.9% of the answerable questions correctly and hallucinated in every answer. With RAG, accuracy was 64.5% and hallucination 19.1%; with the reranker, 78.9% and 4.3%, with 86.8% retrieval recall. With a larger model (gpt-oss-120b) accessed through a free API, accuracy reached 86.8% with no hallucinations, and every answer whose correct passage was retrieved was correct. In the questions about the student's own situation, all 12 computed results were correct. The assistant also reads class schedules, lessons and upcoming assessments from SUAP and understands follow-up questions such as "and in OOP?": in 12 conversations, the score of the second question rose from 5.0 to 8.5. In 16 new questions about the academic calendar and the course plan, accuracy was 15.6% without RAG, 84.4% with RAG and 90.6% with the reranker, a difference of one question between the last two. The results indicate that retrieval quality is the system's main limit and that a small local model is already viable, although a larger model removes the reading errors.

**Keywords:** retrieval-augmented generation; language models; academic assistant; hallucination; academic regulations; SUAP.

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

**Objetivo geral:** desenvolver e avaliar um assistente acadêmico baseado em RAG, executado localmente ou por uma API de modelo de linguagem, que responda às dúvidas de alunos de graduação do IFPI sobre as normas da instituição, citando a fonte de cada informação.

**Objetivos específicos:**

1. Reunir e preparar os documentos normativos da graduação e os PPCs dos cursos do campus Teresina Central, tratando os problemas de extração de texto dos PDFs.
2. Implementar a busca dos trechos relevantes, incluindo a separação entre normas gerais e regras específicas de cada curso.
3. Implementar a geração de respostas com citação da fonte e recusa quando a informação não estiver nos documentos.
4. Disponibilizar o assistente em uma interface de conversa.
5. Avaliar o sistema com um conjunto de perguntas e gabarito, comparando três configurações (sem RAG, RAG e RAG com reranker) quanto à acurácia, à alucinação, à qualidade da busca, às recusas e ao tempo de resposta.
6. Integrar o assistente ao SUAP para responder sobre a situação do próprio aluno, com as contas feitas em código e sem gravar dados pessoais.
7. Comparar o modelo local com um modelo maior acessado por API gratuita, medindo o ganho de qualidade e os limites de uso.

### 1.4 Estrutura do trabalho

O Capítulo 2 apresenta os conceitos de modelos de linguagem, alucinação, RAG, busca vetorial e reranking. O Capítulo 3 discute trabalhos relacionados. O Capítulo 4 descreve a metodologia: documentos, arquitetura, requisitos, modelagem, protocolo de avaliação, integração com o SUAP, uso de um modelo por API e memória de conversa. O Capítulo 5 apresenta e discute os resultados, incluindo as tentativas de melhoria da busca, os erros encontrados no uso e a comparação entre modelos. O Capítulo 6 traz as considerações finais, as limitações e os trabalhos futuros.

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

&#91;embedded content: Arquitetura do sistema · ingestão e consulta, com as duas barreiras contra a alucinação\]

A ingestão roda uma vez; a consulta, a cada pergunta: a memória completa a pergunta de seguimento, a busca e o reranker escolhem os trechos e, se o aluno entrou no SUAP, as contas em código preparam os dados dele para o prompt. A consulta tem duas saídas para a recusa: o limiar, antes do modelo, e a frase de recusa, depois dele.

A cada pergunta, o sistema executa quatro passos:

1. **Busca com vagas reservadas para o PPC.** A pergunta é convertida em embedding e o banco devolve os 20 trechos mais parecidos entre as normas gerais e, se o aluno escolheu um curso, os 10 mais parecidos do PPC desse curso. As vagas existem porque as normas gerais muitas vezes apenas remetem ao PPC ("a carga horária é definida no PPC do curso"); numa busca única, o trecho da norma geral vencia o do PPC, que traz o número. O PPC de um curso nunca entra na resposta de outro.
2. **Reranking.** O bge-reranker-v2-m3 reordena os candidatos e ficam os 4 melhores das normas gerais e os 2 melhores do PPC.
3. **Primeira barreira: limiar.** Se nenhum trecho tem similaridade de cosseno de pelo menos 0,85 com a pergunta (0,82 com o modelo por API; seção 5.2), o sistema responde com uma frase fixa de recusa, sem chamar o modelo de linguagem.
4. **Geração e segunda barreira.** Os trechos, cada um precedido do seu rótulo de citação no formato \[Documento, Art. X, p. Y\], entram no prompt junto com o curso do aluno e a pergunta. O prompt, em português, impõe seis regras: responder somente com base nos trechos; se eles não bastarem, dizer exatamente a frase de recusa; citar o rótulo após cada afirmação; nunca inventar prazos, valores, percentuais ou números de artigo; responder em linguagem simples, com até 150 palavras; e responder exatamente o que foi perguntado, sem tirar conclusões do que a norma deixa de dizer (regra acrescentada no fim do trabalho; seção 5.13). O modelo roda com temperatura 0, para que a mesma pergunta gere sempre a mesma resposta. Se a resposta contém a frase de recusa, o sistema a substitui pela recusa completa, que orienta o aluno a procurar a Coordenação do curso.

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
| RF15 | Consultar a situação do aluno no SUAP (faltas, notas, exame final, horas pendentes, histórico), com as contas feitas em código | Importante |
| RF16 | Estimar a conclusão do curso a partir do histórico do aluno e da matriz curricular | Desejável |
| RF17 | Oferecer modo de demonstração com alunos fictícios | Importante |
| RF18 | Usar modelo de linguagem local ou por API, escolhido por configuração, com modelos de reserva | Importante |
| RF19 | Coletar a avaliação (útil ou não útil) de cada resposta na versão pública | Desejável |
| RF20 | Responder sobre horários de aula, aulas dadas, materiais e próximas avaliações do aluno, lidos do SUAP | Importante |
| RF21 | Entender perguntas de seguimento ("e em POO?") com as últimas trocas da conversa e mostrar como a pergunta foi entendida | Importante |
| RF22 | Dizer ao aluno, em vez de recusar sem explicar, quando o dado pedido não vem da API do SUAP (requerimentos, pedidos, matrícula) | Importante |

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

&#91;embedded content: Diagrama de casos de uso\]

O aluno usa apenas a interface de conversa: pergunta, escolhe o curso, entra com o SUAP (ou com um aluno de demonstração) e faz perguntas de seguimento. O SUAP aparece como sistema externo. As tarefas de manutenção e avaliação são executadas por scripts de linha de comando.

&#91;embedded content: Diagrama de sequência de uma pergunta\]

Uma pergunta passa pela memória de conversa, pela busca, pelo reranker e pelo limiar antes de chegar ao modelo de linguagem; os dados do SUAP, lidos uma vez no login e guardados só na sessão, entram no prompt quando a pergunta é sobre a situação do aluno. Quando o limiar não é atingido, o modelo não é chamado.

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
| Modelo por API | gpt-oss-120b via Groq (reservas: Qwen3.8 27B e gpt-oss-20b) | Modelo aberto muito maior, sem custo dentro da cota diária (seção 4.9) |
| Acesso ao SUAP | API REST oficial do SUAP, com token JWT, via httpx | Recursos documentados; a senha só é usada para obter o token |
| Empacotamento | Docker | Reconstrói o índice a partir dos PDFs e roda em CPU, para a versão pública |

O modelo de linguagem foi escolhido na versão *instruct*. A versão padrão publicada no Ollama com o mesmo nome ("qwen3:4b") é a variante de raciocínio, que escreve uma longa cadeia de pensamento antes de responder: em um teste, levou 68 s, contra 5 a 10 s da versão *instruct*, com a mesma resposta.

### 4.7 Protocolo de avaliação

A avaliação usou seis conjuntos de perguntas, separados para que nenhum ajuste do sistema fosse feito com as perguntas que medem o resultado:

| Conjunto | Perguntas | Uso |
| --- | --- | --- |
| Calibração | 15 respondíveis e 12 fora do escopo | Escolher o limiar de similaridade |
| Desenvolvimento | 20 respondíveis | Escolher o reranker e o número de candidatos |
| Gabarito | 38 respondíveis e 9 fora do escopo | Medir o desempenho final; nunca usado para ajustes |
| Sem resposta nas normas | 9 sem resposta nos documentos, com assunto vizinho, e 8 respondíveis do desenvolvimento | Medir a recusa quando a resposta não está escrita (seção 5.13) |
| Calendário e PPC | 16: 8 do calendário e 8 do PPC de ADS, escritas depois da avaliação principal | Comparar sem RAG, RAG e RAG + reranker nesses dois documentos (seção 5.14) |
| Conversas | 12 conversas de duas perguntas: 4 sobre as normas e 8 sobre a situação de alunos fictícios | Medir a memória de conversa (seção 5.15) |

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

### 4.8 Integração com o SUAP

As normas dizem a regra, mas não a situação de cada aluno. Para responder perguntas como "quantas faltas ainda posso ter em Banco de Dados II?", o assistente se conecta ao SUAP (Sistema Unificado de Administração Pública), o sistema acadêmico do IFPI, pela API oficial (INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DO PIAUÍ, 2026), documentada em `suap.ifpi.edu.br/api/docs`. O módulo fica em `src/suap.py`.

**Acesso.** O aluno informa matrícula e senha na barra lateral. A senha é usada uma única vez, para obter um token de acesso (`/api/token/pair`), e não é guardada. Com o token, o sistema lê quatro recursos:

| Recurso da API | O que fornece |
| --- | --- |
| `ensino/meus-dados-aluno/` | curso, matriz, IRA, forma de ingresso |
| `ensino/meus-periodos-letivos/` | períodos cursados pelo aluno |
| `ensino/disciplinas/{ano.período}/` | por disciplina: carga horária, faltas, frequência, notas, médias e situação |
| `ensino/requisitos-conclusao/` | horas esperadas, cumpridas e pendentes de cada requisito do curso |

O recurso `meu-boletim`, que traria os mesmos dados do boletim, respondeu com erro interno do servidor (HTTP 500) em todos os períodos durante os testes, por isso o sistema usa `disciplinas/{ano.período}`. O formato desses recursos foi conferido com um modo de diagnóstico que imprime apenas os nomes e tipos dos campos, sem os valores do aluno.

**Contas em código.** Modelos de linguagem erram aritmética, então nenhum número sobre o aluno é calculado pela IA. O código aplica as regras da Organização Didática e entrega à IA um bloco "Situação do aluno" com os resultados prontos:

- **Limite de faltas:** 25% da carga horária, pela frequência mínima de 75% (Art. 114); faltas restantes = limite − faltas atuais.
- **Exame final:** média semestral abaixo de 4,0 reprova sem exame; entre 4,0 e 7,0, com frequência suficiente, o aluno faz exame e precisa de nota 12 − MS para a média final (MS + EF)/2 chegar a 6,0 (Art. 115).
- **Horas pendentes:** lidas dos requisitos de conclusão.

Nas perguntas pessoais, os Arts. 114 e 115 entram sempre no contexto, independentemente da busca, para que a IA cite a regra usada na conta. Duas regras foram acrescentadas ao prompt: usar os números exatamente como vieram, sem refazer contas, e nunca afirmar datas, previsões ou conclusões que não estejam nos dados.

**Previsão de conclusão.** A pergunta "quando vou me formar?" depende de pré-requisitos e da oferta de disciplinas. A matriz curricular de ADS foi transcrita do PPC (37 disciplinas obrigatórias, com módulo, carga horária e pré-requisitos; os totais conferem com as 1.720 horas obrigatórias informadas pelo SUAP). O código cruza a matriz com o histórico do aluno e simula semestre a semestre: em cada semestre entram as disciplinas pendentes ofertadas e com os pré-requisitos cumpridos. Como o sistema não sabe o que o campus vai ofertar, a resposta traz três cenários:

1. **Pior caso:** cada disciplina ofertada uma vez por ano, no semestre do seu módulo (o curso tem entrada anual).
2. **Melhor caso:** cada disciplina ofertada em todo semestre.
3. **Com quebra de pré-requisito:** até duas disciplinas cursadas junto com o seu pré-requisito, como permite a RN 192/2023 (que não admite quebra para TCC nem para componentes extensionistas).

Nas perguntas sobre formatura, os Arts. 2º e 6º da RN 192/2023 também entram no contexto.

**Privacidade.** Os dados do aluno ficam só na memória da sessão; as interações que usam o SUAP são gravadas no log sem a resposta. Quando a IA roda por API externa (seção 4.9), a situação do aluno (faltas, notas e horas) vai junto com a pergunta para o serviço da IA, e a interface avisa isso no login; a senha nunca sai do caminho entre o sistema e o SUAP. Um modo de demonstração com dois alunos fictícios permite usar e avaliar a funcionalidade sem dados reais.

**Horários, aulas, avaliações e histórico.** Depois da primeira versão, o módulo passou a ler também as próximas avaliações cadastradas pelos professores (`minhas-proximas-avaliacoes`), as turmas do período (`minhas-turmas-virtuais` e `minha-turma-virtual`: horário, sala, professores, últimas aulas e materiais) e o histórico dos períodos anteriores. O SUAP escreve o horário em código, como "2N12 / 4N34" (segunda à noite, 1º e 2º horários; quarta à noite, 3º e 4º), que o sistema converte em texto; os horários de relógio de cada aula dependem do campus e não vêm da API. Esses blocos só entram no prompt quando a pergunta trata deles (por exemplo, "que aula eu tenho amanhã?"): com as avaliações e o histórico em toda pergunta, a regra citada caiu de 10 para 8 em 10 na avaliação da seção 5.12, porque o texto a mais confundiu o modelo pequeno. A data do dia passou a trazer o dia da semana, para "amanhã" e "na sexta" funcionarem. Se o SUAP não devolve um desses dados, ou se o login é anterior a essa função, o sistema avisa a IA, que diz ao aluno que não conseguiu carregá-lo, em vez de recusar como se a norma não existisse. A documentação da API não descreve o formato de professores, aulas e materiais, então o código os lê de forma tolerante; essa parte foi testada só com alunos fictícios, e o formato do horário segue a convenção do SUAP sem verificação com dados reais.

### 4.9 Modelo por API e versão pública

O modelo local de 4 bilhões de parâmetros é o maior que cabe na placa de vídeo de 6 GB junto com o reranker, e parte dos seus erros vem de ler mal trechos corretos (seção 5.6). Para medir o efeito de um modelo maior e permitir uma versão aberta ao público, que não pode depender do computador do autor, o sistema passou a aceitar dois provedores de modelo, escolhidos por configuração (`src/llm.py`):

- **Local (padrão):** Ollama com o Qwen3 4B; nada sai do computador.
- **API no padrão OpenAI:** qualquer serviço compatível. Foram testados o Gemini (Google AI Studio) e a Groq.

O plano gratuito do Gemini permitiu apenas 20 requisições por dia no modelo usado, o que não basta nem para uma rodada de avaliação. A Groq oferece o gpt-oss-120b, modelo aberto da OpenAI com 120 bilhões de parâmetros (OPENAI, 2025), com cota gratuita de 1.000 requisições e 200 mil tokens por dia por modelo e 8 mil tokens por minuto. Como cada resposta usa cerca de 4 mil tokens (instruções mais seis trechos), a cota diária corresponde a cerca de 50 respostas por modelo. Três medidas lidam com esses limites:

1. **Espera automática:** no limite por minuto, o sistema espera o tempo indicado pelo serviço e tenta de novo; em sobrecarga (HTTP 503), tenta até três vezes.
2. **Modelos de reserva:** quando a cota diária do gpt-oss-120b acaba, a resposta sai pelo Qwen3.8 27B e depois pelo gpt-oss-20b, que têm cotas próprias; o registro guarda o modelo que respondeu.
3. **Mensagem ao aluno:** se todas as cotas acabarem, a interface avisa, em vez de mostrar um erro técnico.

**Versão pública.** Uma variável de configuração (`VERSAO_PUBLICA=1`) prepara o sistema para um site aberto: mostra um aviso de que é um protótipo não oficial, acrescenta botões de avaliação (útil/não útil) a cada resposta, limita a 30 as perguntas por sessão e desliga o login do SUAP, para que ninguém digite a senha institucional num site que não é do IFPI. O sistema foi empacotado em um contêiner Docker que reconstrói o índice a partir dos PDFs oficiais e roda a busca só em CPU. Nessa condição, o reranker bge-reranker-v2-m3 levou 49 s por busca em 2 núcleos; a versão pública usa o reranker menor mmarco-mMiniLMv2 (4,5 s por busca), que no conjunto de desenvolvimento teve recall de 23/33, contra 25/33 do bge. O contêiner foi testado localmente; a publicação no Hugging Face Spaces não foi concluída porque a conta gratuita usada recebeu cota zero de servidores.

### 4.10 Memória de conversa

Até aqui cada pergunta era tratada sozinha: "e em POO?", logo depois de uma pergunta sobre faltas em Banco de Dados II, não tinha como ser respondida. A memória de conversa (`llm.pergunta_completa`) resolve isso antes da busca. Com as três últimas trocas, a IA reescreve a nova mensagem como uma pergunta que se entende sozinha ("quantas faltas ainda posso ter em Programação Orientada a Objetos?") e, quando o aluno está conectado ao SUAP, troca siglas pelo nome da disciplina dele. A busca, a decisão de usar os dados do SUAP e a resposta usam a pergunta reescrita, e a interface mostra "Entendi como: …" acima da resposta, para o aluno conferir como a pergunta foi entendida. A primeira pergunta de uma conversa não passa pela reescrita. O custo é uma chamada a mais à IA por pergunta de seguimento; com a API, ela usa o modelo menor (gpt-oss-20b), que tem cota própria. O botão "Nova conversa" apaga a memória. O prompt está no Apêndice A e a avaliação, na seção 5.15.

## 5 Resultados e discussão

Com RAG e reranker, o assistente acertou 78,9% das perguntas respondíveis e alucinou em 4,3% das respostas; o mesmo modelo sem acesso aos documentos acertou 28,9% e alucinou em todas. A qualidade da busca explica a maior parte da diferença entre as configurações.

### 5.1 O sistema em funcionamento

O assistente responde pela interface de conversa ou pela linha de comando. Para "posso trancar a matrícula no primeiro período?", ele recupera os Arts. 53 a 55 da Organização Didática (seção "Do Trancamento de Matrícula") e responde que não, porque o trancamento exige o primeiro período concluído, citando o Art. 54. A mesma pergunta sobre atividades complementares recebe respostas diferentes conforme o curso escolhido: 100 horas em ADS, 120 horas em Radiologia e 220 horas em Física, cada uma tirada do PPC do próprio curso. No caso de Física, o PPC chama essas atividades de "Atividades Teórico-Práticas de Aprofundamento" (ATPA), e o reranker foi o que permitiu encontrá-las.

&#91;image: Tela inicial do assistente\]

*Figura — Tela inicial: escolha do curso e login do SUAP (ou aluno de demonstração) na barra lateral, apresentação e perguntas de exemplo.*

&#91;image: Resposta com a fonte numerada\]

*Figura — Resposta sobre trancamento de matrícula, com a citação numerada e o link para o PDF oficial.*

&#91;image: Trechos consultados abertos\]

*Figura — Trechos das normas consultados para a resposta, com a seção de origem de cada um.*

&#91;image: Resposta tirada do PPC do curso\]

*Figura — Pergunta que depende do curso, respondida com base no PPC de ADS.*

&#91;image: Recusa de pergunta fora do escopo\]

*Figura — Pergunta fora do escopo recusada pelo limiar, sem chamar o modelo de linguagem (0,5 s).*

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

Com o modelo por API (seção 4.9), o limiar foi revisto no fim do trabalho, porque esse modelo recusa sozinho o que não está nos trechos. Em 0,85, ele barrava 2 das 48 perguntas respondíveis da calibração e do desenvolvimento, entre elas "as notas vão de quanto a quanto?" (Art. 113). Em 0,82, nenhuma respondível é barrada, e as 5 perguntas fora do escopo que passaram a chegar ao modelo foram todas recusadas por ele. O modo por API passou a usar 0,82; o modo local manteve 0,85.

### 5.3 Resultados gerais

&#91;embedded content: Planilhas julgadas eval/results/avaliacao\_20261026\_0924.csv e \_0946.csv · 47 perguntas\]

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

&#91;embedded content: Planilhas julgadas eval/results/ · 38 perguntas respondíveis, por tipo\]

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

### 5.9 Tentativas de melhorar a busca

Como a busca concentra as falhas restantes, três técnicas foram testadas depois da avaliação principal. Para não contaminar o gabarito, todas foram escolhidas no conjunto de desenvolvimento, ampliado de 20 para 33 perguntas com 13 perguntas novas em linguagem de aluno sobre artigos que o gabarito não usa.

| Técnica | Recall no desenvolvimento | Resultado no gabarito | Decisão |
| --- | --- | --- | --- |
| Sem alteração (referência) | 25/33 | acurácia 78,9%, alucinação 4,3% | mantida |
| Reescrita da pergunta pelo Qwen3 4B | 26/33 | não avaliada | descartada: +1,4 s por pergunta |
| Versão 2: perguntas sintéticas, reranker com contexto, limiar pela relevância | 30/33 | acurácia 78,9%, alucinação 6,4% | descartada |
| Expansão da pergunta (reescrita + HyDE) pelo gpt-oss-120b | 28/33 | não avaliada | desligada por padrão |

**Versão 2.** O modelo local gerou 1.477 perguntas em linguagem de aluno para os 366 trechos das normas gerais (técnica *doc2query*; NOGUEIRA et al., 2019), indexadas junto com os trechos; o reranker passou a ler cada trecho com as suas perguntas geradas, a busca a trazer 40 candidatos, e o limiar a usar a nota do reranker (0,3, calibrado nas 27 perguntas de calibração). No desenvolvimento, o recall subiu de 25 para 30 de 33. No gabarito, a acurácia ficou igual: a busca passou a acertar R07 e R27, mas perdeu R10 e R21, o novo limiar bloqueou R03, e duas respostas pioraram na leitura (R12 e R19); a alucinação subiu para 6,4% e o tempo médio para 12,2 s. A versão foi descartada e guardada em um ramo do repositório (`experimento-v2`). O resultado mostra o valor de separar desenvolvimento e teste: uma melhora de 5 perguntas em 33 não se repetiu nas 38 perguntas do gabarito. Durante esse experimento, uma pergunta do gabarito (R10) foi usada por engano como teste rápido; nenhum ajuste foi feito a partir dela.

**Expansão da pergunta.** Com o modelo maior disponível por API (seção 4.9), a pergunta do aluno passa a gerar duas consultas extras: a própria pergunta reescrita com os termos técnicos das normas e um artigo de norma imaginário que a responderia (técnica HyDE; GAO et al., 2022). O reranker dá a cada trecho a maior nota entre as três versões. No desenvolvimento, o recall subiu de 25 para 28 de 33 com o gpt-oss-120b e para 26 com o gpt-oss-20b. A técnica ficou disponível, mas desligada por padrão: o ganho é pequeno diante de duas chamadas a mais por pergunta, que somam alguns segundos e consomem a cota diária gratuita.

### 5.10 Erros encontrados no uso

O uso do assistente com perguntas livres, fora do gabarito, revelou erros que a avaliação não media. A maioria não vinha do modelo de linguagem, mas de dados mal divididos ou de informação que o sistema não tinha.

| Erro observado | Causa | Correção |
| --- | --- | --- |
| "Quando termina o semestre?" respondido com as datas do campus Angical | a tabela do calendário, com mais de 20 campi, ficava em poucos trechos, e o modelo trocava as linhas | cada campus virou um trecho; a busca filtra pelo campus do curso do aluno, ou pelo campus citado na pergunta |
| Nenhuma noção de "próximo" ou "atual" | o sistema não informava a data | a data do dia entra no prompt |
| "Quais disciplinas tenho no 1º período?" sem resposta | a matriz curricular sai quebrada da extração do PDF | a matriz transcrita (seção 4.8) é indexada como um trecho por módulo |
| Previsão de formatura em 2026.2 para um aluno com 660 h pendentes | a pergunta pedia um dado que não existia, e o modelo o inventou | previsão calculada em código; regra no prompt proibindo previsões fora dos dados |
| Previsão que ignorava uma reprovação | a primeira versão dividia as horas pendentes por uma média por período | simulação semestre a semestre com pré-requisitos e oferta (seção 4.8) |
| "Banco de Dados II" tratada como "Banco de Dados I" | comparação de nomes por trecho de texto | comparação por nome inteiro |
| Citação do Art. 114 com página 17 em vez de 27 | o modelo copiou o rótulo com erro | o código troca a citação pelo rótulo exato do trecho com o mesmo documento e artigo |
| Resposta do modelo por API sem fontes na tela, achada ao tirar as capturas da interface | o gpt-oss-120b escreveu a citação com colchetes de largura total (【Documento, Art. 54, p. 17】), que o código não reconhecia como fonte | os colchetes de largura total viram colchetes comuns na saída do modelo (llm.chamar\_llm); não repeti a avaliação completa depois dessa correção |

No calendário, após a correção, "quando termina o semestre?" passou a responder 22/12/2026, a data correta do campus Teresina Central para 2026.2, e a pergunta sobre o campus Floriano continuou correta.

Um tipo de erro permanece: quando a resposta não está escrita nas normas, o modelo tende a responder a pergunta vizinha que os trechos recuperados respondem, em vez de dizer que as normas não tratam do assunto. Perguntado se as disciplinas são ofertadas todo semestre, o assistente respondeu que o regime do curso é semestral, o que é verdade, mas não responde à pergunta; as normas indexadas não definem a frequência de oferta. O gabarito não mede esse comportamento, porque suas perguntas fora do escopo tratam de assuntos sem nenhuma relação com as normas. A seção 5.13 mede esse comportamento e o efeito de uma regra acrescentada ao prompt para contê-lo.

### 5.11 Modelo maior por API

Com o gpt-oss-120b no lugar do Qwen3 4B, a acurácia subiu de 78,9% para 86,8% e a alucinação caiu de 4,3% para zero. As 47 perguntas foram rodadas com a mesma busca (embeddings + bge-reranker-v2-m3, 4 + 2 trechos) e julgadas pelos mesmos critérios. A rodada com o modelo maior já incluía o calendário dividido por campus e a data no prompt (seção 5.10), que mudaram os trechos recuperados em três perguntas (R25, R30 e R36), sem alterar o recall nem a nota delas, que estavam corretas nas duas rodadas.

| Métrica | Qwen3 4B (local) | gpt-oss-120b (API Groq) |
| --- | --- | --- |
| Acurácia (38 respondíveis) | 78,9% | **86,8%** |
| Taxa de alucinação (47) | 4,3% | **0%** |
| Recall da busca | 86,8% | 86,8% |
| Recusa indevida | 10,5% | 13,2% |
| Recusa correta fora do escopo | 100% | 88,9% |
| Citação correta | 73,7% | 60,5% |
| Tempo médio | 10,4 s | 17,6 s |

O ganho vem todo da leitura. Quatro perguntas melhoraram (R11, R18, R19 e R31) e nenhuma piorou. Em R11, R18 e R19, o modelo pequeno lia o trecho certo e concluía o contrário da norma; o maior acertou as três. Em todas as 32 perguntas em que a busca trouxe o trecho esperado e o limiar não bloqueou, a resposta do gpt-oss-120b foi correta. As cinco falhas restantes (R06, R07, R09, R10 e R27) são da busca ou do limiar, e em todas o modelo recusou em vez de inventar.

Três números pedem leitura cuidadosa. A recusa indevida subiu porque, em R07, o modelo pequeno respondia vagamente sem o trecho certo e o maior passou a recusar, o que é o comportamento desejado. A citação correta caiu por formato, não por erro: o gpt-oss-120b às vezes escreve o rótulo com outros colchetes ou troca a página pelo parágrafo ("Art. 162, § 1º"), e a métrica automática exige o rótulo exato. O tempo médio inclui as esperas impostas pelo limite de 8 mil tokens por minuto, já que a avaliação envia as perguntas em sequência; uma pergunta isolada levou cerca de 6 s. Na única pergunta fora do escopo respondida ("o IFPI tem convênio com alguma academia?"), o modelo começou com "sim", entendendo academia como instituição acadêmica, mas concluiu que os documentos não citam convênio específico; a resposta recebeu nota 0,5, sem alucinação.

A troca tem custos. As perguntas passam a sair do computador, e o plano gratuito limita o uso a cerca de 50 respostas por dia por modelo. Por isso o modo local continua sendo o padrão; no modo por API, quem conecta o SUAP é avisado de que faltas e notas vão junto com a pergunta.

### 5.12 Perguntas sobre a situação do aluno

Nas 12 perguntas sobre a situação de dois alunos fictícios, todos os resultados calculados foram corretos, e a regra da norma foi citada nas 10 perguntas que exigiam citação. Aqui a resposta certa é calculável, então a correção é automática (`eval/avaliar_suap.py`): verifica se a resposta contém o valor esperado (faltas restantes, nota necessária no exame, situação, horas pendentes) e se cita o artigo que fundamenta a conta. Os perfis cobrem uma aluna regular e um aluno em risco, com casos como frequência acima do limite, média abaixo de 4,0 e direito a exame final.

| Versão do módulo | Resultado certo | Regra citada | Recusa indevida | Tempo médio |
| --- | --- | --- | --- | --- |
| Inicial | 12/12 | 4/10 | 0/12 | 16,8 s |
| Com correção dos rótulos de citação | 12/12 | 8/10 | 0/12 | 16,4 s |
| Com previsão e quebra de pré-requisito só nas perguntas sobre formatura | 12/12 | **10/10** | 0/12 | **13,8 s** |
| Com avaliações e histórico em toda pergunta | 12/12 | 8/10 | 0/12 | 16,0 s |
| Com avaliações e histórico só nas perguntas sobre eles | 12/12 | 9/10 | 0/12 | 13,6 s |
| Com horários e aulas, memória de conversa e dia da semana | 12/12 | 8/10 | 0/12 | 17,2 s |

O modelo foi o Qwen3 4B local. Os números nunca erraram, porque vêm prontos do código; o que variou foi a citação. Na primeira versão, o modelo escrevia "Art. 115, § 1º" no lugar do rótulo exato, ou atribuía o limite de faltas ao PPC. A correção automática dos rótulos (seção 5.10) resolveu a maior parte. A última melhora veio de enxugar o contexto: com menos texto que não interessa à pergunta, o modelo pequeno se confunde menos e responde mais rápido.

As três últimas linhas da tabela são rodadas feitas depois da implementação das avaliações, do histórico, dos horários e da memória, todas com o Qwen3 4B local. O número nunca errou; a regra citada variou entre 8 e 9 de 10 conforme o que entra no contexto. Em "Vou passar em Sistemas Operacionais?", o modelo cita o Art. 115, que é a regra correta para média abaixo de 4,0, mas a verificação automática só aceita o Art. 114; nas perguntas sobre faltas, às vezes cita o PPC ou um artigo vizinho no lugar do Art. 114.

**Testes com dados reais.** O autor testou o módulo com a própria conta do SUAP. O login, os dados do aluno, os períodos, as disciplinas de cada período e os requisitos de conclusão foram lidos corretamente; o boletim (`meu-boletim`) falhou em todos os períodos, como descrito na seção 4.8. Os testes revelaram os dois erros de previsão da tabela da seção 5.10, ambos corrigidos. Por envolver dados pessoais, esses testes não foram registrados nem entram nas métricas.

### 5.13 Perguntas sem resposta nas normas

Para medir o erro descrito na seção 5.10, foi montado um conjunto de 9 perguntas cuja resposta não está nos documentos, mas cujo assunto é vizinho de algo que está, como "posso fazer o estágio em uma empresa de outra cidade?", ao lado do regulamento de estágio, e "posso escrever e defender o meu TCC em inglês?", ao lado do regulamento de TCC. A ausência da resposta foi conferida no texto dos documentos. Para verificar se a correção prejudicaria as perguntas que têm resposta, foram usadas junto 8 perguntas respondíveis do conjunto de desenvolvimento. O gabarito não foi usado. O modelo foi o gpt-oss-120b.

A correção foi uma sexta regra no prompt (Apêndice A): responder exatamente o que foi perguntado, recusar quando os trechos tratam do assunto mas não do ponto exato, e não tirar conclusões do que a norma deixa de dizer ("não proíbe, então pode").

| Resultado | Sem a regra 6 | Com a regra 6 |
| --- | --- | --- |
| Sem resposta: recusadas | 7/9 | 7/9 |
| Respondíveis: corretas | 4/8 | 4/8 |
| Respondíveis: erradas | 1/8 | **0/8** |
| Respondíveis: recusadas | 3/8 | 4/8 |

O efeito foi pequeno e no sentido desejado: a única resposta errada, sobre interromper o curso fora do prazo, virou recusa, e nenhuma resposta correta se perdeu. As duas perguntas sem resposta que continuaram sendo respondidas seguem o mesmo padrão: diante de uma lista do que a norma permite, o modelo conclui que o caso perguntado também é permitido (estágio em outra cidade e disciplina obrigatória a distância). Com só 9 perguntas, a regra não foi mais ajustada, para não adaptar o sistema ao próprio teste.

Na revisão do limiar (seção 5.2), duas perguntas fora do escopo foram respondidas: "quem é o atual reitor?" e "qual o valor da bolsa PIBIC em 2026?". Não há invenção: as duas respostas vêm da Política de Assistência Estudantil, de 2021. Mas, para quem pergunta pelo valor atual, a resposta pode estar desatualizada.

### 5.14 Calendário e PPC, com e sem reranker

Um professor do curso, consultado sobre o projeto, sugeriu investigar se o reranker melhora as respostas sobre o PPC e o calendário acadêmico, comparando os resultados com e sem ele e conferindo as respostas com os documentos oficiais. O gabarito principal tem poucas perguntas desses dois documentos (2 do calendário e 7 do PPC), o que não permite concluir nada sobre o calendário. Por isso foi montado um conjunto complementar de 16 perguntas novas, 8 do calendário e 8 do PPC de ADS, escritas como um aluno perguntaria (7 diretas, 7 com palavras do dia a dia e 2 que combinam dois trechos) e sobre fatos que o gabarito e o desenvolvimento não usam. Duas perguntas do calendário citam outro campus (Picos e Teresina Zona Sul), para medir a troca de campus descrita na seção 5.10. O rascunho das perguntas foi feito com auxílio de um modelo de linguagem, e cada resposta esperada e cada trecho de origem foi conferido contra o texto indexado. O conjunto foi escrito depois dos ajustes do sistema e não foi usado para ajustá-lo.

Foram rodadas as três configurações do gabarito principal, com o Qwen3 4B local: sem RAG, RAG com busca só por embeddings e RAG com o reranker bge-reranker-v2-m3. Dois avaliadores independentes julgaram as 48 respostas pelos critérios da seção 4.7, o segundo às cegas (respostas embaralhadas, sem a configuração que as gerou); ambos eram modelos de linguagem. Concordaram em 47 das 48 notas (kappa ponderado de 0,98) e em 47 das 48 marcas de alucinação (kappa de 0,96). Os resultados usam as notas do primeiro avaliador.

| Configuração | Acerto | Alucinação | Busca trouxe o trecho certo | Citação correta | Tempo médio |
| --- | --- | --- | --- | --- | --- |
| Sem RAG | 15,6% | 16/16 | — | — | 4,1 s |
| RAG | 84,4% | 2/16 | 81,2% | 75,0% | 5,6 s |
| RAG + reranker | **90,6%** | **1/16** | **93,8%** | 75,0% | 11,1 s |

| Documento | Configuração | Acerto | Busca trouxe o trecho certo |
| --- | --- | --- | --- |
| Calendário (8) | Sem RAG | 12,5% | — |
| Calendário (8) | RAG | 87,5% | 87,5% |
| Calendário (8) | RAG + reranker | **93,8%** | **100%** |
| PPC (8) | Sem RAG | 18,8% | — |
| PPC (8) | RAG | 81,2% | 75,0% |
| PPC (8) | RAG + reranker | **87,5%** | **87,5%** |

Sem os documentos, o modelo inventou em todas as 16 respostas: deu como fim do semestre 2026.1 "15 de julho de 2026" (o calendário diz 03/07/2026), apontou uma "Resolução nº 13, de 2023" como a do calendário de 2026 e citou normas que não existem ("Regulamento Geral do IFPI, Art. 12"). As duas respostas sem RAG com nota 1 acertaram o fato (o calendário vale para os dois níveis; 15 dias e 30 minutos para a banca), mas com fonte inventada. Com RAG, o acerto passou de 15,6% para 84,4%.

O reranker levou o acerto de 84,4% para 90,6% e fez a busca trazer o trecho certo em 15 das 16 perguntas, contra 13 sem ele. A diferença entre os dois é de uma pergunta (14,5 contra 13,5 pontos de 16): o reranker melhorou 3 respostas (C03, P07 e P08) e piorou 2, por meia nota cada (C06 e P02). Em C03 a busca trouxe o trecho nas duas configurações, e o modelo só recusou sem o reranker. Com 16 perguntas, isso não permite afirmar um ganho: é coerente com o gabarito principal (de 64,5% para 78,9%), mas reforça a hipótese sem prová-la. O reranker custa tempo: 11,1 s por resposta, contra 5,6 s.

Os erros com RAG têm três origens. Em P07, sobre o diploma, o PPC diz que ele é emitido a quem for aprovado em todas as unidades obrigatórias e cumprir a carga horária total, mas as duas configurações acrescentaram o estágio supervisionado obrigatório, que em ADS é optativo; sem o reranker, a busca nem trouxe a página 98. Em P02, sobre os pré-requisitos do TCC, o reranker levou o modelo a citar só Elaboração de Projeto, que o texto do PPC destaca, e a omitir as disciplinas 24 a 30 da matriz, que o RAG sem reranker listou. Em P08, sobre atividades complementares, a resposta sem reranker inventou que os cursos precisam ser ofertados pelo IFPI, e a com reranker respondeu pela RN 258/2026, que traz limites diferentes dos do PPC (10 a 20 h por curso, contra 15 h/a, até 45 h/a). Os documentos divergem entre si, e o assistente não decide qual prevalece.

Duas ressalvas. A resposta esperada de P08 foi ampliada depois da rodada, para aceitar também a RN 258/2026; pela resposta original, só com o PPC, o acerto com o reranker seria 87,5% em vez de 90,6%. E o conjunto é pequeno, foi redigido com auxílio de um modelo de linguagem e julgado por modelos de linguagem.

### 5.15 Memória de conversa

Para medir a memória de conversa (seção 4.10), foram montadas 12 conversas de duas perguntas em que a segunda só se entende com a primeira: 4 sobre as normas (por exemplo, "posso trancar a matrícula no primeiro período?" seguida de "e se eu já estiver no terceiro?") e 8 sobre a situação dos dois alunos fictícios ("quantas faltas ainda posso ter em Banco de Dados II?" seguida de "e em POO?"). A segunda pergunta foi respondida duas vezes, com o Qwen3 4B local: sozinha, como o sistema fazia antes, e com a primeira troca como memória. Cada resposta recebeu nota 1, 0,5 ou 0, pelos critérios da seção 4.7, de um único avaliador, um modelo de linguagem, sem o segundo avaliador às cegas das outras avaliações.

| Conversas | Sem memória | Com memória |
| --- | --- | --- |
| Sobre as normas (4) | 1,0 de 4 | 1,5 de 4 |
| Sobre a situação do aluno (8) | 4,0 de 8 | **7,0 de 8** |
| Total (12) | 5,0 de 12 (41,7%) | **8,5 de 12 (70,8%)** |

A memória melhorou a resposta em 8 conversas, piorou em 2 e deixou igual em 2. Sem memória, a pergunta curta foi recusada ("e em POO?", "e a nota mínima?") ou respondida com a situação inteira do aluno, em vez da disciplina pedida (os professores de todas as disciplinas no lugar do professor de uma). Com memória, o assistente respondeu o que foi perguntado: "e em POO?" teve como resposta as 10 faltas restantes, e "quem é o professor?", o professor da aula de sexta.

As duas conversas em que a memória piorou mostram o risco de a reescrita ser feita por um modelo pequeno. Em "e de estágio?", a pergunta virou "quantas horas de estágio eu preciso em ADS?" e a resposta passou a dizer que o aluno precisa de 40 h de estágio, lendo a linha de atividades complementares do PPC, quando em ADS o estágio é optativo; sem memória, a mesma pergunta recebeu a resposta certa. Em "e em Programação Web I?", a reescrita inventou uma premissa ("eu tô com problema de frequência também, não é?") e a resposta falou de outras disciplinas. Numa terceira ("e se eu já estiver no terceiro?"), a reescrita não trouxe o assunto (trancamento) e a resposta falou da matriz curricular; sem memória a pergunta foi recusada, e a nota foi 0 nas duas.

Três das 12 conversas (a do trancamento, a das faltas em POO e a do professor da aula de sexta) repetem exemplos que usei para ajustar o prompt de reescrita. Sem elas, o resultado é 6,5 de 9 com memória e 4,5 de 9 sem.

### 5.16 O que o assistente acrescenta à consulta direta ao SUAP

O SUAP já mostra ao aluno os próprios dados. O que o assistente acrescenta é transformar esses dados em respostas a perguntas, junto com a regra da norma que se aplica, e responder o que o SUAP não tem, que são as normas. A tabela a seguir compara o dado que a API do SUAP entrega com a resposta do assistente.

| O aluno quer saber | O que o SUAP entrega | O que o assistente acrescenta |
| --- | --- | --- |
| Quantas faltas ainda pode ter | faltas e carga horária de cada disciplina | o limite (25% da carga horária), quantas faltas restam e a regra (Organização Didática, Art. 114) |
| Se vai para o exame final e quanto precisa tirar | as notas e a média semestral | com média entre 4,0 e 7,0, a nota mínima no exame (12 menos a média semestral) e a regra (Art. 115); sem média lançada, a regra e o aviso |
| Quando vai se formar | as horas pendentes dos requisitos de conclusão | simulação semestre a semestre, com pré-requisitos, melhor e pior caso de oferta e quebra de pré-requisito (só para ADS) |
| Quando é a próxima prova | as avaliações cadastradas pelos professores | a resposta direta, com disciplina e data |
| Que aula tem amanhã e onde | o horário, em código, e o local | o código em texto (dia, turno e horários), com a data e o dia da semana de hoje |
| Se pode trancar a matrícula | nada: é uma regra da norma, não um dado do aluno | a regra, com artigo e página |
| A mesma dúvida, no caso dele ("e se eu já estiver no terceiro?") | nada | a memória das últimas trocas e a norma combinada com a situação do aluno |

O limite está no que a API não entrega: o andamento de pedidos e requerimentos (por exemplo, de atividades complementares), a matrícula e os documentos. Quando o aluno pergunta sobre isso, o assistente diz o que consegue ver no SUAP e manda consultar o próprio SUAP, em vez de recusar como se a norma não existisse.

## 6 Considerações finais

Este trabalho mostrou que um assistente RAG executado localmente, com modelos abertos e sem custo, responde corretamente à maior parte das dúvidas sobre as normas da graduação do IFPI, citando a fonte e quase sem alucinar: 78,9% de acurácia e 4,3% de alucinação, contra 28,9% e 100% do mesmo modelo sem os documentos. Com um modelo maior acessado por API gratuita, a acurácia chegou a 86,8%, sem alucinações. Integrado ao SUAP, o assistente também responde sobre a situação do próprio aluno, com os 12 resultados calculados corretos na avaliação com alunos fictícios. Em 16 perguntas novas sobre o calendário e o PPC, o reranker levou o acerto de 84,4% (RAG) para 90,6%, uma diferença de uma pergunta que, sozinha, não permite afirmar um ganho. A memória de conversa elevou o acerto das perguntas de seguimento de 5,0 para 8,5 em 12, mas em duas conversas a reescrita da pergunta feita pelo modelo pequeno piorou a resposta.

Todos os objetivos específicos foram cumpridos. Os 17 documentos foram preparados, com tratamento dos defeitos de extração dos PDFs e delimitação do escopo à graduação (objetivo 1). A busca separa normas gerais e regras de cada curso, com vagas reservadas para o PPC e reranking (objetivo 2). A geração cita a fonte e recusa o que não está nos documentos, com duas barreiras (objetivo 3). A interface de conversa está disponível (objetivo 4). A avaliação comparou três configurações com um gabarito fechado antes dos testes (objetivo 5). O assistente lê faltas, notas e requisitos do SUAP e calcula em código o que o aluno pergunta (objetivo 6). O modelo local foi comparado com um modelo de 120 bilhões de parâmetros por API, com os ganhos e os limites de uso medidos (objetivo 7).

Cinco conclusões vão além dos números:

1. **A busca é o fator decisivo.** Com o trecho certo em mãos, o modelo acertou 89,4% das perguntas; sem ele, 10%. Melhorar a busca rendeu mais do que qualquer ajuste no modelo.
2. **O reranker mudou o tipo de erro.** Além de acertar mais, o sistema passou a recusar quando não encontrou a resposta, em vez de responder com base em um trecho parecido. Em um assistente institucional, uma recusa é um erro barato; uma regra inventada, não.
3. **Um modelo pequeno basta, mas um maior elimina os erros de leitura.** Um modelo de 4 bilhões de parâmetros, em uma placa de vídeo doméstica, foi suficiente para um assistente útil, sem custo e sem enviar dados a terceiros. Com o gpt-oss-120b, toda resposta cujo trecho certo foi recuperado saiu correta; o que resta de erro está na busca.
4. **Números sobre o aluno se calculam em código.** Na integração com o SUAP, a IA errou quando precisou inventar um dado ausente (a previsão de formatura) e nunca errou quando recebeu os números prontos. A divisão de trabalho que funcionou: o código calcula, a busca traz a regra, a IA só redige.
5. **Separar desenvolvimento e teste evitou um falso ganho.** A versão 2 da busca melhorou 5 perguntas em 33 no conjunto de desenvolvimento e nada no gabarito. Sem um gabarito intocado, ela teria sido adotada como melhoria.

### 6.1 Limitações e ameaças à validade

- **Julgamento por modelos de linguagem.** As notas e as marcas de alucinação foram atribuídas por dois modelos de linguagem, com alta concordância entre si (kappa de 0,87 e 0,98). Isso mostra que os critérios são aplicáveis de forma consistente, mas não substitui o julgamento humano: avaliadores humanos poderiam divergir nos casos limítrofes, especialmente nas notas parciais. Para reduzir essa limitação, o autor revisou à mão uma amostra de 20 respostas sorteadas (8 da configuração RAG + reranker, 6 da RAG e 6 da sem RAG), excluídas as recusas corretas de perguntas fora do escopo, e concordou com todas as notas e marcas de alucinação atribuídas (planilha eval/results/revisao\_humana.xlsx). A amostra é pequena e o revisor é o próprio autor, o que não elimina o viés de confirmação.
- **Tamanho do gabarito.** 47 perguntas dão uma boa visão, mas as diferenças pequenas (de uma ou duas perguntas) não devem ser lidas como significativas. As diferenças principais (28,9% → 64,5% → 78,9%) são grandes o bastante para não depender disso.
- **Autoria do gabarito.** As perguntas foram escritas a partir dos documentos, e não coletadas de alunos reais. Perguntas reais podem ser mais vagas ou misturar assuntos.
- **Um curso no gabarito.** As perguntas simulam um aluno de ADS; os PPCs dos outros 8 cursos foram testados apenas pontualmente.
- **Documentos.** Faltam os PPCs de três cursos do campus, não publicados no site do IFPI, e os PPCs usados são as versões publicadas, que podem não ser as vigentes. O próprio PPC de ADS tem inconsistências, como um trecho copiado do PPC de Tecnologia em Alimentos e a menção a um sexto módulo em um curso de cinco.
- **Sem teste com usuários.** O sistema não foi avaliado por alunos quanto à usabilidade e à utilidade percebida.
- **Memória de conversa limitada.** A memória usa só as três últimas trocas e reescreve a pergunta com o modelo de linguagem; com o Qwen3 4B, a reescrita piorou 2 de 12 conversas (inventou uma premissa e deixou de trazer o assunto), e a avaliação tem só 12 conversas, 3 delas repetindo exemplos usados para ajustar o prompt, e um único avaliador (seção 5.15). Não foi testada com o modelo maior.
- **Perguntas sem resposta nas normas.** Quando a resposta não está escrita nos documentos mas o assunto é vizinho, o modelo às vezes conclui a resposta a partir do que a norma permite. Com a regra 6, ele recusou 7 de 9 dessas perguntas (seção 5.13), mas o conjunto é pequeno e não faz parte do gabarito.
- **Alterações depois da avaliação principal.** O calendário por campus, a data no prompt, a matriz indexada e as regras das perguntas pessoais vieram depois da rodada com o Qwen3 4B. A rodada com o gpt-oss-120b incluía as duas primeiras; o efeito da matriz no gabarito (pergunta R27) não foi medido. A regra 6 do prompt e o limiar 0,82 do modo por API vieram depois das duas rodadas e foram medidos apenas nos conjuntos de calibração, desenvolvimento e sem resposta; os números do gabarito não os incluem. A rodada final com essas mudanças não foi feita porque o plano gratuito da API limita o uso a cerca de 50 respostas por dia por modelo.
- **Conjuntos complementares pequenos.** O conjunto de calendário e PPC (16 perguntas) foi escrito depois dos ajustes do sistema, com auxílio de um modelo de linguagem, e a resposta esperada de uma pergunta (P08) foi ampliada depois da rodada para aceitar também a RN 258/2026; pela resposta original, o acerto com o reranker seria 87,5% em vez de 90,6%. Diferenças de uma pergunta entre RAG e RAG + reranker não são significativas.
- **Dados novos do SUAP sem teste com dados reais.** Horários, aulas, materiais e próximas avaliações foram implementados a partir da documentação da API e testados com alunos fictícios; o formato de professores, aulas e materiais não é documentado, o horário em código segue a convenção do SUAP sem verificação, e os horários de relógio não vêm da API.
- **Documentos que divergem.** O PPC e o regulamento de atividades complementares de 2026 dão limites diferentes para cursos de idiomas e informática, e o assistente não decide qual vale (seção 5.14).
- **Documentos desatualizados.** O sistema responde com o que está escrito, mesmo que o documento seja antigo. Perguntas sobre o reitor atual e o valor da bolsa PIBIC em 2026 foram respondidas com base na Política de Assistência Estudantil de 2021 (seção 5.13).
- **Modelo por API.** As perguntas saem do computador; o plano gratuito limita o uso a cerca de 50 respostas por dia por modelo; e os serviços mudam sem aviso: dois modelos planejados (gemini-2.5-flash e llama-3.3-70b-versatile) deixaram de estar disponíveis durante o trabalho, o que dificulta reproduzir os resultados no futuro.
- **SUAP.** O recurso de boletim da API falhou em todos os períodos; o login usa matrícula e senha, e não o OAuth do SUAP, que exige registro institucional do aplicativo; a avaliação usou alunos fictícios, e os dados reais foram testados apenas pelo autor. A previsão de conclusão só existe para ADS, depende de os nomes das disciplinas no SUAP coincidirem com os da matriz e supõe aprovação em tudo daqui para frente.
- **Versão pública não publicada.** O contêiner foi testado localmente, mas a hospedagem gratuita escolhida não liberou servidor para a conta usada.

### 6.2 Trabalhos futuros

- **Busca híbrida e expansão da pergunta**, combinando a busca vetorial com busca por palavras-chave e avaliando no gabarito a expansão da pergunta (reescrita + HyDE), que melhorou o desenvolvimento de 25 para 28 de 33, para os casos como "prova de proficiência" e "certificação de conhecimentos".
- **Mais perguntas sem resposta nas normas**, para medir com mais segurança a regra 6 e testar outras formas de evitar conclusões tiradas do que a norma não diz, e a data de cada documento na resposta, para o aluno saber quando a regra pode estar desatualizada.
- **Horários de relógio e teste com contas reais**, para que "que horas começa minha aula?" tenha resposta e para verificar o formato dos dados de turmas, aulas e materiais que a API não documenta.
- **Login do SUAP por OAuth**, com o aplicativo registrado na instituição, para que o aluno autorize o acesso sem digitar a senha em outro sistema, e matrizes curriculares dos demais cursos para a previsão de conclusão.
- **Publicação da versão pública**, em hospedagem com memória suficiente para a busca, e uso dos botões de avaliação para coletar erros reais.
- **Mais cursos e campi**, completando os PPCs e acompanhando as novas versões das normas.
- **Avaliação com alunos**, com perguntas reais e questionário de usabilidade.
- **Memória de conversa**, reescrevendo a pergunta só quando ela não se entende sozinha e avaliando com o modelo maior, que deve errar menos ao interpretar perguntas curtas.

## Referências

AMARAL, Vitor Mateus R. do; SILVEIRA, Luiza Espinosa; RIGO, Paula D.; LUNARDI, Gabriel M. A RAG-powered academic chatbot with ontology-driven factual verification. *In*: SIMPÓSIO BRASILEIRO DE BANCO DE DADOS (SBBD), 40., 2025, Fortaleza. **Anais Estendidos** \[...\]. Porto Alegre: Sociedade Brasileira de Computação, 2025. p. 404-414. DOI: 10.5753/sbbd\_estendido.2025.247988. Disponível em: https://sol.sbc.org.br/index.php/sbbd\_estendido/article/view/37615. Acesso em: 26 out. 2026.

BAAI. **bge-reranker-v2-m3**. Hugging Face, 2024. Disponível em: https://huggingface.co/BAAI/bge-reranker-v2-m3. Acesso em: 26 out. 2026.

BRASIL. **Lei nº 13.709, de 14 de agosto de 2018**. Lei Geral de Proteção de Dados Pessoais (LGPD). Brasília, DF: Presidência da República, 2018. Disponível em: https://www.planalto.gov.br/ccivil\_03/\_ato2015-2018/2018/lei/l13709.htm. Acesso em: 26 out. 2026.

BRITO, José Vinicius A. de; SILVEIRA, Raquel. RODI: Robô da Organização Didática Inteligente. **Revista Eletrônica de Iniciação Científica em Computação**, Porto Alegre, v. 23, n. 1, p. 1-6, 2025. DOI: 10.5753/reic.2025.3974. Disponível em: https://journals-sol.sbc.org.br/index.php/reic/article/view/3974. Acesso em: 26 out. 2026.

BROWN, Tom B. *et al*. Language models are few-shot learners. *In*: ADVANCES IN NEURAL INFORMATION PROCESSING SYSTEMS, 33., 2020. **Proceedings** \[...\]. 2020. p. 1877-1901. Disponível em: https://proceedings.neurips.cc/paper/2020/hash/1457c0d6bfcb4967418bfb8ac142f64a-Abstract.html. Acesso em: 26 out. 2026.

CABRAL, João Pedro Freire. **Chatbot inteligente para acesso a regulamentos acadêmicos**: um sistema de recuperação de informações baseado em RAG. 2025. Trabalho de Conclusão de Curso (Bacharelado em Engenharia de Computação) – Universidade Federal do Rio Grande do Norte, Natal, 2025. Disponível em: https://repositorio.ufrn.br/handle/123456789/61922. Acesso em: 26 out. 2026.

CHEN, Jianlyu; XIAO, Shitao; ZHANG, Peitian; LUO, Kun; LIAN, Defu; LIU, Zheng. M3-Embedding: multi-linguality, multi-functionality, multi-granularity text embeddings through self-knowledge distillation. *In*: FINDINGS OF THE ASSOCIATION FOR COMPUTATIONAL LINGUISTICS: ACL 2024, Bangkok. **Proceedings** \[...\]. ACL, 2024. p. 2318-2335. DOI: 10.18653/v1/2024.findings-acl.137. Disponível em: https://aclanthology.org/2024.findings-acl.137/. Acesso em: 26 out. 2026.

ES, Shahul; JAMES, Jithin; ESPINOSA ANKE, Luis; SCHOCKAERT, Steven. RAGAs: automated evaluation of retrieval augmented generation. *In*: CONFERENCE OF THE EUROPEAN CHAPTER OF THE ASSOCIATION FOR COMPUTATIONAL LINGUISTICS: SYSTEM DEMONSTRATIONS, 18., 2024, St. Julian's. **Proceedings** \[...\]. ACL, 2024. p. 150-158. DOI: 10.18653/v1/2024.eacl-demo.16. Disponível em: https://aclanthology.org/2024.eacl-demo.16/. Acesso em: 26 out. 2026.

GAO, Luyu; MA, Xueguang; LIN, Jimmy; CALLAN, Jamie. Precise zero-shot dense retrieval without relevance labels. **arXiv preprint** arXiv:2212.10496, 2022. Disponível em: https://arxiv.org/abs/2212.10496. Acesso em: 29 out. 2026.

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

INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DO PIAUÍ. **SUAP API**: documentação da API do Sistema Unificado de Administração Pública. Teresina: IFPI, 2026. Disponível em: https://suap.ifpi.edu.br/api/docs/. Acesso em: 28 out. 2026.

JI, Ziwei; LEE, Nayeon; FRIESKE, Rita; YU, Tiezheng; SU, Dan; XU, Yan; ISHII, Etsuko; BANG, Ye Jin; MADOTTO, Andrea; FUNG, Pascale. Survey of hallucination in natural language generation. **ACM Computing Surveys**, v. 55, n. 12, p. 1-38, 2023. DOI: 10.1145/3571730. Disponível em: https://doi.org/10.1145/3571730. Acesso em: 26 out. 2026.

KARPUKHIN, Vladimir; OGUZ, Barlas; MIN, Sewon; LEWIS, Patrick; WU, Ledell; EDUNOV, Sergey; CHEN, Danqi; YIH, Wen-tau. Dense passage retrieval for open-domain question answering. *In*: CONFERENCE ON EMPIRICAL METHODS IN NATURAL LANGUAGE PROCESSING (EMNLP), 2020, Online. **Proceedings** \[...\]. ACL, 2020. p. 6769-6781. DOI: 10.18653/v1/2020.emnlp-main.550. Disponível em: https://aclanthology.org/2020.emnlp-main.550/. Acesso em: 26 out. 2026.

LEWIS, Patrick; PEREZ, Ethan; PIKTUS, Aleksandra; PETRONI, Fabio; KARPUKHIN, Vladimir; GOYAL, Naman; KÜTTLER, Heinrich; LEWIS, Mike; YIH, Wen-tau; ROCKTÄSCHEL, Tim; RIEDEL, Sebastian; KIELA, Douwe. Retrieval-augmented generation for knowledge-intensive NLP tasks. *In*: ADVANCES IN NEURAL INFORMATION PROCESSING SYSTEMS, 33., 2020. **Proceedings** \[...\]. 2020. p. 9459-9474. Disponível em: https://proceedings.neurips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html. Acesso em: 26 out. 2026.

MAGESH, Varun; SURANI, Faiz; DAHL, Matthew; SUZGUN, Mirac; MANNING, Christopher D.; HO, Daniel E. Hallucination-free? Assessing the reliability of leading AI legal research tools. **Journal of Empirical Legal Studies**, v. 22, n. 2, p. 216-242, 2025. DOI: 10.1111/jels.12413. Disponível em: https://doi.org/10.1111/jels.12413. Acesso em: 26 out. 2026.

NOGUEIRA, Rodrigo; CHO, Kyunghyun. Passage re-ranking with BERT. **arXiv preprint** arXiv:1901.04085, 2019. Disponível em: https://arxiv.org/abs/1901.04085. Acesso em: 26 out. 2026.

NOGUEIRA, Rodrigo; YANG, Wei; LIN, Jimmy; CHO, Kyunghyun. Document expansion by query prediction. **arXiv preprint** arXiv:1904.08375, 2019. Disponível em: https://arxiv.org/abs/1904.08375. Acesso em: 29 out. 2026.

OPENAI. gpt-oss-120b & gpt-oss-20b model card. **arXiv preprint** arXiv:2508.10925, 2025. Disponível em: https://arxiv.org/abs/2508.10925. Acesso em: 29 out. 2026.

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
6. Responda exatamente o que foi perguntado. Se os trechos tratam do assunto, mas nenhum responde ao ponto exato da pergunta, diga a frase da regra 2. Não tire conclusões do que a norma deixa de dizer (por exemplo, "não proíbe, então pode") e não responda a uma pergunta parecida no lugar da que foi feita.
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

Regras acrescentadas ao prompt quando o aluno está conectado ao SUAP (a regra 1 passa a incluir "e na situação do aluno"):

```text
7. A "Situação do aluno" vem do boletim dele no SUAP, com as contas já feitas pelo sistema. Se a pergunta for sobre a situação dele, use esses números exatamente como estão (não refaça contas), diga que vêm do boletim no SUAP e, se algum trecho trouxer a regra que se aplica, cite-o com o rótulo.
8. Nunca afirme datas, previsões ou conclusões sobre a situação do aluno que não estejam escritas na "Situação do aluno". Se a pergunta pedir algo que não está lá, diga o que os dados mostram e que o sistema não consegue calcular o resto.
```

Em toda pergunta, a mensagem enviada ao modelo traz também a data do dia ("Data de hoje: dd/mm/aaaa, dia da semana, para saber o que já passou e o que ainda vem") e o curso escolhido pelo aluno.

Prompt da reescrita das perguntas de seguimento (memória de conversa, seção 4.10); a mensagem do usuário traz a lista de disciplinas do aluno, quando há, as últimas trocas e a nova mensagem:

```text
Você recebe o começo de uma conversa entre um aluno e o assistente acadêmico do IFPI e a nova mensagem do aluno. A nova mensagem pode depender da conversa ("e em Banco de Dados?", "e se eu já tiver concluído?", "qual o prazo disso?").

Reescreva a nova mensagem como uma pergunta completa, que se entenda sozinha, trazendo da conversa o que ela deixou subentendido (disciplina, assunto, documento). Mantenha a pergunta na voz do aluno ("eu", "minha"). Escreva as disciplinas pelo nome completo (por exemplo, "POO" -> "Programação Orientada a Objetos"), usando a lista de disciplinas do aluno, se houver. Se a mensagem já se entende sozinha, devolva-a igual. Não responda à pergunta e não acrescente fontes, artigos ou documentos. Escreva só a pergunta, em uma linha.
```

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
