# Assistente Acadêmico RAG do IFPI

Assistente que responde dúvidas de alunos de **graduação do IFPI** sobre as normas
da instituição (Organização Didática, regulamentos de TCC, estágio, atividades
complementares, calendário, assistência estudantil e PPCs dos cursos), citando o
documento, o artigo e a página de cada informação. Quando a resposta não está nos
documentos, ele recusa em vez de inventar.

Usa RAG (*Retrieval-Augmented Generation*): busca os trechos das normas mais
relevantes para a pergunta e entrega só esses trechos a um modelo de linguagem,
que responde com base neles. Tudo roda **localmente e de graça**: nenhuma pergunta
ou dado do aluno sai do computador.

Trabalho de Conclusão de Curso — Tecnologia em Análise e Desenvolvimento de
Sistemas, IFPI Campus Teresina Central.

## Resultados

Avaliação com 47 perguntas e gabarito fechado antes dos testes (`eval/perguntas.csv`):

| Configuração | Acurácia | Alucinação | Recall da busca |
| --- | --- | --- | --- |
| Sem RAG (só o modelo) | 28,9% | 100% | — |
| RAG (busca por embeddings) | 64,5% | 19,1% | 71,1% |
| RAG + reranker | **78,9%** | **4,3%** | **86,8%** |

Detalhes e planilhas julgadas em `eval/results/`. A arquitetura está em
[docs/arquitetura.md](docs/arquitetura.md) e os requisitos em
[docs/requisitos.md](docs/requisitos.md).

## Requisitos

- Linux, Python 3.12 e [uv](https://docs.astral.sh/uv/) (ou `python -m venv`)
- [Ollama](https://ollama.com) para rodar o modelo de linguagem
- Placa de vídeo NVIDIA com 6 GB (testado numa RTX 3050) e 16 GB de RAM.
  Sem placa de vídeo funciona, mas bem mais devagar.
- Cerca de 6 GB livres em disco para os modelos

## Instalação

```bash
# 1. Ambiente Python
uv venv -p 3.12 .venv
uv pip install -p .venv/bin/python -r requirements.txt

# 2. Modelo de linguagem (Qwen3 4B, versão instruct)
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen3:4b-instruct

# 3. Modelos de busca (embeddings e reranker), baixados para modelos/
HF_HUB_OFFLINE=0 .venv/bin/python -c "
from huggingface_hub import snapshot_download as d
d('intfloat/multilingual-e5-small', local_dir='modelos/multilingual-e5-small')
d('BAAI/bge-reranker-v2-m3', local_dir='modelos/bge-reranker-v2-m3')"

# 4. Indexar os documentos (cria o banco em chroma_db/)
.venv/bin/python src/ingest.py
```

Use a tag `qwen3:4b-instruct`, não `qwen3:4b`: a segunda é a versão *Thinking*,
que sempre raciocina antes de responder e fica cerca de 10 vezes mais lenta.

Com os modelos em `modelos/`, o projeto funciona sem internet.

## Uso

**Interface de chat:**

```bash
.venv/bin/streamlit run src/app.py
```

Abre em http://localhost:8501. Escolha o curso na barra lateral para incluir o PPC
dele nas respostas.

**Linha de comando:**

```bash
.venv/bin/python src/answer.py "Posso trancar a matrícula no primeiro período?"
.venv/bin/python src/answer.py "Quantas horas de atividades complementares preciso fazer?" \
    --curso "Tecnologia em Radiologia (Teresina Central)"
.venv/bin/python src/answer.py "Posso trancar a matrícula no primeiro período?" --sem-rag
.venv/bin/python src/retrieve.py "segunda chamada"        # só a busca, sem a IA
.venv/bin/python src/inspect_chunks.py                    # confere os trechos indexados
```

## Avaliação

```bash
.venv/bin/python eval/avaliar.py                 # roda as 47 perguntas, com e sem RAG
.venv/bin/python eval/avaliar.py --modo rag      # só com RAG
.venv/bin/python eval/avaliar.py --resumo eval/results/<planilha>.csv   # recalcula depois de julgar
.venv/bin/python eval/dev_busca.py               # compara configurações da busca (conjunto de desenvolvimento)
.venv/bin/python eval/calibrar_limiar.py         # calibra o limiar de similaridade
```

O script gera uma planilha em `eval/results/` com as métricas automáticas (recall
da busca, citação correta, recusas) e duas colunas para julgamento humano:
`nota` (1, 0,5 ou 0) e `alucinou` (s/n).

Os ajustes do sistema são feitos só com `eval/dev.csv` e com as perguntas da
calibração. As perguntas de `eval/perguntas.csv` nunca são usadas para ajustar
nada; senão o resultado deixa de valer.

## Adicionar um documento ou curso

1. Coloque o PDF em `data/pdfs/`.
2. Acrescente uma linha em `data/documentos.csv` com o nome de citação, o título
   oficial e o link. Para um PPC, preencha também `curso` e `campus`; para uma
   norma que vale para todos os cursos, deixe essas colunas vazias.
3. Rode `.venv/bin/python src/ingest.py`.

O curso novo aparece sozinho no seletor da interface.

## Configuração

Os valores podem ser trocados num arquivo `.env` na raiz, sem mexer no código:

| Variável | Padrão | O que faz |
| --- | --- | --- |
| `LLM_MODEL` | `qwen3:4b-instruct` | Modelo do Ollama que escreve as respostas |
| `RERANKER` | `BAAI/bge-reranker-v2-m3` | Reranker; vazio desliga |
| `TOP_K` / `TOP_K_PPC` | 4 / 2 | Trechos das normas gerais / do PPC enviados à IA |
| `CANDIDATOS` / `CANDIDATOS_PPC` | 20 / 10 | Candidatos que o reranker reordena |
| `LIMIAR_SIMILARIDADE` | 0.85 | Abaixo disso, recusa sem chamar a IA |
| `EMBEDDING_MODEL` | `intfloat/multilingual-e5-small` | Modelo de embeddings |
| `MAX_TOKENS_CHUNK` / `SOBREPOSICAO_TOKENS` | 450 / 50 | Tamanho e sobreposição dos trechos longos |

## Estrutura

```
src/
  config.py          configurações centrais
  ingest.py          PDF -> texto limpo -> trechos -> ChromaDB
  retrieve.py        busca (embeddings + reranker, filtro por curso)
  answer.py          monta o prompt, chama o Ollama, aplica as recusas, registra o log
  app.py             interface Streamlit
  inspect_chunks.py  conferência dos trechos
data/
  pdfs/              documentos oficiais
  documentos.csv     catálogo: nome de citação, link, curso e campus
  processed/         texto extraído e trechos de cada PDF (JSON, para conferência)
eval/
  perguntas.csv      gabarito da avaliação final (47 perguntas)
  dev.csv            conjunto de desenvolvimento (20 perguntas)
  avaliar.py, dev_busca.py, calibrar_limiar.py
  results/           planilhas das rodadas, julgadas
docs/                arquitetura e requisitos
```

## Limitações conhecidas

- Atende só a graduação; as regras exclusivas dos cursos técnicos foram retiradas
  da busca;
- PPCs disponíveis: 9 cursos do campus Teresina Central. Os de Ciências
  Biológicas, Matemática e Química não estão publicados no site do IFPI. As
  versões são as publicadas no site e podem não ser as vigentes (o site, por
  exemplo, publica o PPC de ADS de 2018; o projeto usa o de 2022).
- A busca ainda falha quando o aluno usa palavras muito diferentes das da norma
  (ex.: "faltas" × "frequência", "prova de proficiência" × "certificação de
  conhecimentos").
- O assistente não guarda o histórico da conversa: cada pergunta é independente.
