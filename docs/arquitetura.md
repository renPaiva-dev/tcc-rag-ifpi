# Arquitetura

O sistema tem duas partes. A **ingestão** roda uma vez (ou quando um documento
muda): transforma os PDFs em trechos pesquisáveis. A **consulta** roda a cada
pergunta: busca os trechos relevantes e pede ao modelo de linguagem uma resposta
baseada só neles. Se o aluno entrou no SUAP, a consulta também usa a situação dele
(faltas, notas, horários, avaliações), com as contas feitas em código. A
**avaliação** mede a consulta com perguntas de gabarito.

Os diagramas estão em Mermaid: o GitHub os desenha, e para a monografia podem ser
exportados como imagem com `npx @mermaid-js/mermaid-cli -i docs/arquitetura.md`.

## Visão geral

```mermaid
flowchart LR
    subgraph Ingestão["Ingestão (src/ingest.py)"]
        PDF[PDFs oficiais<br/>data/pdfs] --> EXT[Extração do texto<br/>PyMuPDF]
        CAT[Catálogo<br/>documentos.csv] --> SEG
        EXT --> LIMP[Limpeza<br/>ligaduras, cabeçalhos,<br/>rodapés] --> SEG[Divisão em trechos<br/>1 por artigo]
        SEG --> EMB1[Embeddings<br/>multilingual-e5-small]
    end
    EMB1 --> DB[(ChromaDB<br/>1.815 trechos)]
    subgraph Consulta["Consulta (retrieve.py + answer.py)"]
        P[Pergunta + curso] --> MEM[Memória de conversa<br/>reescreve o seguimento]
        MEM --> EMB2[Embedding<br/>da pergunta]
        EMB2 --> BUSCA[Busca por similaridade<br/>20 gerais + 10 do PPC]
        BUSCA --> RR[Reranker<br/>bge-reranker-v2-m3]
        RR --> LIM{Similaridade<br/>≥ limiar?<br/>0,85 local · 0,82 API}
        LIM -- não --> REC[Recusa fixa]
        LIM -- sim --> LLM["Qwen3 4B (Ollama) ou<br/>gpt-oss-120b (API)<br/>4 + 2 trechos no prompt"]
        SUAP[(SUAP do aluno<br/>dados da sessão)] -.-> CONTAS[Contas em código<br/>faltas, notas, horários]
        CONTAS -.-> LLM
        LLM --> CHK{IA disse que<br/>não sabe?}
        CHK -- sim --> REC
        CHK -- não --> R[Resposta com citações]
    end
    DB --> BUSCA
    R --> UI[Interface Streamlit<br/>src/app.py]
    REC --> UI
    R --> LOG[(logs/interacoes.jsonl)]
    REC --> LOG
```

## Ingestão

1. **Extração.** O PyMuPDF lê cada página. Tabelas (matriz curricular, tabela de
   atividades complementares, calendário) são lidas célula por célula, e cada
   linha vira "COLUNA: valor; COLUNA: valor" (ex.: "CAMPUS: TERESINA CENTRAL;
   INÍCIO 2026/1: 02/02/2026"). Assim o valor não perde o significado mesmo
   quando o trecho não contém o cabeçalho da tabela.
2. **Limpeza.**
   - Alguns PDFs do IFPI extraem ligaduras como uma letra maiúscula
     ("InsBtuto" = Instituto). Para cada letra suspeita, o sistema testa as
     substituições possíveis ("ti", "tí", "fi"...) e escolhe a que transforma
     mais palavras em palavras que existem nos documentos; no empate, a que gera
     as palavras mais frequentes.
   - Cabeçalhos e rodapés repetidos em todas as páginas são removidos.
3. **Divisão em trechos.** Cada artigo vira um trecho, guardando parte,
   capítulo, seção, artigo e página. Artigos longos (mais de 450 tokens) são
   divididos com 50 tokens de sobreposição. Documentos sem artigos (PPCs) são
   divididos por tamanho.
4. **Escopo.** Trechos de seções exclusivas dos cursos técnicos (avaliação,
   recuperação, progressão parcial, conselho de classe) ficam marcados no JSON
   e fora do banco. Sem isso, a regra do técnico ("média 6,0", Art. 93) aparecia
   no lugar da regra da graduação (Art. 114).
5. **Indexação.** Cada trecho recebe um cabeçalho de contexto (documento,
   capítulo, seção) e vira um vetor com o `multilingual-e5-small`. Os PPCs
   recebem o metadado `curso`; as normas gerais ficam com `curso` vazio.

## Consulta

```mermaid
sequenceDiagram
    actor Aluno
    participant UI as Interface (app.py)
    participant A as answer.py
    participant R as retrieve.py
    participant DB as ChromaDB
    participant RR as Reranker
    participant L as llm.py
    participant LLM as Modelo (Ollama ou API)
    participant S as SUAP

    Aluno->>UI: login no SUAP (uma vez)
    UI->>S: matrícula e senha
    S-->>UI: dados do aluno (ficam só na sessão)
    Aluno->>UI: pergunta + curso escolhido
    UI->>A: responder(pergunta, curso, aluno, anteriores)
    A->>L: pergunta_completa(pergunta, anteriores)
    L->>LLM: reescreve o seguimento
    LLM-->>A: pergunta que se entende sozinha
    A->>R: buscar(pergunta completa, curso)
    R->>DB: 20 trechos mais parecidos (normas gerais)
    R->>DB: 10 trechos mais parecidos (PPC do curso)
    R->>RR: reordenar candidatos
    RR-->>R: 4 gerais + 2 do PPC
    R-->>A: trechos com similaridade e relevância
    alt maior similaridade < limiar
        A-->>UI: recusa fixa (IA não é chamada)
    else
        A->>LLM: prompt com regras + trechos rotulados + dados da sessão, se a pergunta pede
        LLM-->>UI: resposta aos poucos (streaming)
        LLM-->>A: resposta completa
        A->>A: detecta a frase de recusa e extrai as citações
        A-->>UI: resposta final + fontes
    end
    A->>A: registra a interação no log
    UI-->>Aluno: resposta, fontes numeradas e trechos consultados
```

**Busca com vagas para o PPC.** As normas gerais muitas vezes só remetem ao PPC
("a carga horária é definida no PPC"). Se a busca fosse única, o trecho da norma
geral sempre venceria o do PPC, que traz o número. Por isso a busca tem duas
partes: 4 trechos das normas gerais e 2 do PPC do curso escolhido. Sem curso,
nenhum PPC entra.

**Reranker.** A busca por embeddings compara a pergunta e o trecho separadamente
e é rápida; o reranker (*cross-encoder*) lê os dois juntos e é mais preciso, mas
lento demais para o banco inteiro. Por isso ele só reordena os candidatos.
No conjunto de desenvolvimento, o recall da busca subiu de 13/20 para 17/20.

**Duas barreiras contra a alucinação.**
1. *Limiar:* se nenhum trecho tem similaridade de pelo menos 0,85 (0,82 com o
   modelo por API), o sistema
   recusa sem chamar a IA. O valor foi calibrado com 15 perguntas respondíveis e
   12 fora do escopo: não bloqueia nenhuma respondível.
2. *Prompt:* a IA deve responder só com base nos trechos, citar o rótulo de cada
   um, nunca inventar números e, se os trechos não bastarem, dizer uma frase fixa
   de recusa, que o código detecta.

**Prompt.** Em português, com o curso do aluno, os trechos precedidos do rótulo
de citação `[Documento, Art. X, p. Y]` e seis regras (só os trechos, recusa
fixa, citar a fonte, não inventar números, até 150 palavras e responder exatamente
o que foi perguntado). Para o aluno logado, mais duas regras sobre os dados do
SUAP. Temperatura 0,
para a mesma pergunta gerar sempre a mesma resposta.

## Casos de uso

```mermaid
flowchart LR
    Aluno(["👤 Aluno"])
    Pesq(["👤 Pesquisador / mantenedor"])
    subgraph Sistema
        UC1([Fazer pergunta])
        UC2([Escolher curso])
        UC3([Ver fontes e trechos])
        UC4([Usar pergunta sugerida])
        UC5([Comparar com e sem RAG])
        UC6([Iniciar nova conversa])
        UC11([Entrar com o SUAP ou aluno de demonstração])
        UC12([Perguntar sobre a minha situação])
        UC13([Fazer pergunta de seguimento])
        UC7([Indexar documentos])
        UC8([Calibrar limiar])
        UC9([Comparar configurações da busca])
        UC10([Avaliar com o gabarito])
    end
    SUAPX(["SUAP, sistema externo"])
    Aluno --- UC1 & UC2 & UC3 & UC4 & UC6 & UC11 & UC12 & UC13
    SUAPX -.- UC11 & UC12
    Pesq --- UC5 & UC7 & UC8 & UC9 & UC10
    UC4 -. inclui .-> UC1
```

## Módulos

```mermaid
classDiagram
    class config {
        TOP_K, TOP_K_PPC
        CANDIDATOS, CANDIDATOS_PPC
        LIMIAR_SIMILARIDADE
        MODELO_LLM, MODELO_RERANKER
        LLM_PROVEDOR, MODELOS_RESERVA, SUAP_HABILITADO
        SECOES_FORA_DO_ESCOPO
    }
    class ingest {
        extrair_paginas(pdf)
        corrigir_ligaduras(linhas, vocabulario)
        remover_repetidos(linhas)
        segmentar(linhas)
        processar_documento(arquivo)
    }
    class retrieve {
        buscar(pergunta, k, curso) list~Trecho~
        reordenar(reranker, pergunta, trechos)
        cursos_disponiveis()
        rotulo_citacao(trecho)
    }
    class llm {
        chamar_llm(prompt, mensagem)
        pergunta_completa(pergunta, anteriores)
    }
    class suap {
        entrar(usuario, senha)
        carregar_aluno(token)
        resumo(aluno, pergunta)
    }
    class answer {
        responder(pergunta, curso, aluno, anteriores) Resultado
        responder_sem_rag(pergunta) Resultado
        registrar(resultado)
    }
    class app {
        mostrar_resposta(resultado)
        numerar_citacoes(resposta)
    }
    class Trecho {
        id, texto, documento, curso
        capitulo, secao, artigo, pagina
        similaridade, relevancia, citacao
    }
    class Resultado {
        pergunta, pergunta_completa, curso, modo, modelo
        resposta, recusou, motivo_recusa
        fontes, citacoes, tempo_ms
    }
    app --> answer
    answer --> retrieve
    answer --> llm
    answer --> suap
    app --> suap
    retrieve ..> Trecho
    answer ..> Resultado
    ingest --> config
    retrieve --> config
    answer --> config
    llm --> config
```

## Avaliação

```mermaid
flowchart LR
    SR[perguntas_sem_resposta.csv<br/>perguntas sem resposta nas normas] --> AV2[avaliar_sem_resposta.py]
    CP[perguntas_calendario_ppc.csv<br/>16 perguntas] --> AV
    CV[conversas.csv<br/>12 conversas] --> AV3[avaliar_conversas.py]
    DEV[dev.csv<br/>20 perguntas] --> DB2[dev_busca.py<br/>escolhe a busca]
    CAL[15 respondíveis +<br/>12 fora do escopo] --> CL[calibrar_limiar.py<br/>escolhe o limiar]
    GAB[perguntas.csv<br/>47 perguntas, fechado antes] --> AV[avaliar.py]
    AV --> PL[Planilha<br/>eval/results]
    PL --> AUTO[Métricas automáticas<br/>recall, citação, recusas]
    PL --> HUM[Julgamento<br/>nota e alucinação]
    AUTO & HUM --> RES[Resumo por configuração]
```

O gabarito tem 38 perguntas respondíveis (diretas, com outras palavras e que
juntam dois artigos) e 9 fora do escopo. Cada pergunta respondível traz a
resposta esperada e o rótulo exato do trecho que a contém. Isso permite medir a
busca (o trecho certo veio?) separadamente da resposta (a IA acertou?).

Separação dos dados: os ajustes (reranker, limiar) usam só o conjunto de
desenvolvimento e as perguntas da calibração. As perguntas do gabarito nunca
foram usadas para ajustar o sistema.

## Tecnologias

| Componente | Escolha | Por quê |
| --- | --- | --- |
| Modelo de linguagem | Qwen3 4B Instruct (Q4) via Ollama; opcionalmente gpt-oss-120b pela Groq | Gratuito, roda em 6 GB de VRAM, bom em português; a API dá um modelo maior, com cota diária |
| Dados do aluno | API oficial do SUAP | Faltas, notas, horários e avaliações do próprio aluno, com contas feitas em código |
| Embeddings | intfloat/multilingual-e5-small | Multilíngue, leve, roda offline |
| Reranker | BAAI/bge-reranker-v2-m3 | Multilíngue; melhor recall no conjunto de desenvolvimento |
| Banco vetorial | ChromaDB | Local, embutido, sem servidor |
| Extração de PDF | PyMuPDF | Rápido e lê tabelas |
| Interface | Streamlit | Interface de chat em Python puro |
| Linguagem | Python 3.12 | Ecossistema de IA |
