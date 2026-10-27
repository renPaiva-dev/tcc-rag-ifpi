"""
Configurações centrais do projeto.

Todos os valores ajustáveis ficam aqui (ou no arquivo .env), para que os
outros módulos não tenham "números mágicos" espalhados pelo código.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Pasta raiz do projeto (a pasta acima de src/)
RAIZ = Path(__file__).resolve().parent.parent

# Lê o arquivo .env (se existir) e coloca os valores nas variáveis de ambiente
load_dotenv(RAIZ / ".env")

# --- Caminhos ---------------------------------------------------------------
PASTA_PDFS = RAIZ / "data" / "pdfs"
PASTA_PROCESSADOS = RAIZ / "data" / "processed"
ARQUIVO_PERGUNTAS_SINTETICAS = PASTA_PROCESSADOS / "perguntas_sinteticas.json"  # ver gerar_perguntas.py
ARQUIVO_DOCUMENTOS = RAIZ / "data" / "documentos.csv"  # nomes oficiais dos PDFs
PASTA_CHROMA = RAIZ / "chroma_db"
ARQUIVO_LOG = RAIZ / "logs" / "interacoes.jsonl"

# --- Embeddings -------------------------------------------------------------
# Modelo multilíngue que roda localmente. Ele transforma textos em vetores
# de números; textos com significado parecido geram vetores próximos.
# Se existe uma cópia local do modelo em modelos/, usamos ela. Assim o projeto
# funciona sem internet e não trava quando a conexão com o Hugging Face está
# ruim. Sem a cópia local, o modelo é baixado do Hugging Face pelo nome.
_modelo_local = RAIZ / "modelos" / "multilingual-e5-small"
MODELO_EMBEDDINGS = os.getenv("EMBEDDING_MODEL") or (
    str(_modelo_local) if _modelo_local.exists() else "intfloat/multilingual-e5-small")

# Com o modelo local, impede a biblioteca de consultar a internet. Por isso
# este arquivo deve ser importado ANTES de sentence_transformers.
if Path(MODELO_EMBEDDINGS).exists():
    os.environ.setdefault("HF_HUB_OFFLINE", "1")

# O modelo e5 lê no máximo 512 tokens por texto. Usamos 450 para sobrar
# espaço para o prefixo "passage: " e para o cabeçalho de contexto do chunk.
MAX_TOKENS_CHUNK = int(os.getenv("MAX_TOKENS_CHUNK", "450"))
SOBREPOSICAO_TOKENS = int(os.getenv("SOBREPOSICAO_TOKENS", "50"))

# --- Banco vetorial ---------------------------------------------------------
NOME_COLECAO = "normas_ifpi"

# --- Escopo: só graduação ----------------------------------------------------
# A Organização Didática repete regras parecidas para cada modalidade (técnico,
# superior...). As seções exclusivas dos cursos técnicos ficam fora do banco;
# senão elas ocupam o lugar das regras da graduação na busca (ex.: Art. 93
# "média 6,0" do técnico anual no lugar do Art. 114 da Educação Superior).
SECOES_FORA_DO_ESCOPO = {
    "rn253_2025_od.pdf": [
        "Educação Profissional Técnica",   # Cap. VIII Seç. II e Cap. XII Seç. I–III
        "Cursos de Formação Inicial e Continuada",
        "Da Pós-Graduação",
        "Dos Estudos de Recuperação",      # Arts. 109–110: só cursos técnicos
        "Da Progressão Parcial",           # Art. 111: só cursos técnicos
        "Do Conselho de Classe",           # Art. 112: só cursos técnicos
        "Das Notificações ao Conselho Tutelar",  # Art. 127: alunos menores
    ],
}

# --- Busca e resposta (usados a partir da Fase 2) ---------------------------
TOP_K = int(os.getenv("TOP_K", "4"))          # trechos das normas gerais
TOP_K_PPC = int(os.getenv("TOP_K_PPC", "2"))  # vagas extras para o PPC do curso do aluno

# Reranker: a busca por embeddings traz CANDIDATOS trechos (CANDIDATOS_PPC do
# PPC) e um modelo cross-encoder, que lê pergunta e trecho juntos, escolhe os
# TOP_K (e TOP_K_PPC) melhores. RERANKER= (vazio) desliga: só embeddings.
# Escolhido no conjunto de desenvolvimento (eval/dev_busca.py): recall 13/20
# sem reranker, 16/20 com mmarco-mMiniLMv2 e 17/20 com bge-reranker-v2-m3.
# Versão 2 (dev com 33 perguntas, banco com as perguntas geradas): 28/33 com
# 20 candidatos e 30/33 com 40.
# Usa a cópia em modelos/<nome> se existir; senão baixa do Hugging Face.
_reranker = os.getenv("RERANKER", "BAAI/bge-reranker-v2-m3")
_reranker_local = RAIZ / "modelos" / Path(_reranker).name
MODELO_RERANKER = str(_reranker_local) if _reranker and _reranker_local.exists() else _reranker
CANDIDATOS = int(os.getenv("CANDIDATOS", "40"))
CANDIDATOS_PPC = int(os.getenv("CANDIDATOS_PPC", "20"))
# Barreira contra perguntas fora do escopo (calibrada em eval/calibrar_limiar.py).
# Sem reranker, usa a similaridade (calibrada no banco sem as perguntas geradas,
# que elevam a similaridade de tudo). Com reranker, usa a relevância dada por
# ele (0 a 1), que separa muito melhor: 0,3 não bloqueia nenhuma respondível e
# deixa passar 2 de 12 fora do escopo (a similaridade, 10 de 12).
LIMIAR_SIMILARIDADE = float(os.getenv("LIMIAR_SIMILARIDADE", "0.85"))
LIMIAR_RELEVANCIA = float(os.getenv("LIMIAR_RELEVANCIA", "0.3"))
# A tag "qwen3:4b" do Ollama é a versão Thinking-2507, que sempre raciocina antes
# de responder (lenta e ignora think=False). A "instruct" é o mesmo modelo sem isso.
MODELO_LLM = os.getenv("LLM_MODEL", "qwen3:4b-instruct")
