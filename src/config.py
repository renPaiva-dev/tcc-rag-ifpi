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

# Tabelas em que cada linha é um assunto independente (ex.: uma linha por
# campus). Cada linha que começa com o prefixo vira um trecho próprio, precedido
# do título; sem isso, um trecho junta vários campi e a IA troca as datas de um
# campus pelas de outro.
TABELAS_UMA_LINHA_POR_TRECHO = {
    "rn263_2026_calendario.pdf": (
        "CAMPUS:", "Início e término dos semestres letivos de 2026 (1º semestre = 2026/1, "
                   "2º semestre = 2026/2) no campus:"),
}

# --- Busca e resposta (usados a partir da Fase 2) ---------------------------
TOP_K = int(os.getenv("TOP_K", "4"))          # trechos das normas gerais
TOP_K_PPC = int(os.getenv("TOP_K_PPC", "2"))  # vagas extras para o PPC do curso do aluno

# Reranker: a busca por embeddings traz CANDIDATOS trechos (CANDIDATOS_PPC do
# PPC) e um modelo cross-encoder, que lê pergunta e trecho juntos, escolhe os
# TOP_K (e TOP_K_PPC) melhores. RERANKER= (vazio) desliga: só embeddings.
# Escolhido no conjunto de desenvolvimento (eval/dev_busca.py): recall 13/20
# sem reranker, 16/20 com mmarco-mMiniLMv2 e 17/20 com bge-reranker-v2-m3.
# Usa a cópia em modelos/<nome> se existir; senão baixa do Hugging Face.
_reranker = os.getenv("RERANKER", "BAAI/bge-reranker-v2-m3")
_reranker_local = RAIZ / "modelos" / Path(_reranker).name
MODELO_RERANKER = str(_reranker_local) if _reranker and _reranker_local.exists() else _reranker
CANDIDATOS = int(os.getenv("CANDIDATOS", "20"))
CANDIDATOS_PPC = int(os.getenv("CANDIDATOS_PPC", "10"))

# A tag "qwen3:4b" do Ollama é a versão Thinking-2507, que sempre raciocina antes
# de responder (lenta e ignora think=False). A "instruct" é o mesmo modelo sem isso.
# Onde roda o modelo de linguagem:
#   LLM_PROVEDOR=ollama (padrão): local, nada sai do computador;
#   LLM_PROVEDOR=api: API no padrão OpenAI. O padrão é a Groq (gratuita, com
#   limite de uso); a chave vai em GROQ_API_KEY (ou LLM_API_KEY) no .env.
#   Usado na versão pública, que não tem placa de vídeo nem dados do SUAP.
LLM_PROVEDOR = os.getenv("LLM_PROVEDOR", "ollama")
LLM_API_URL = os.getenv("LLM_API_URL", "https://api.groq.com/openai/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY") or os.getenv("GROQ_API_KEY", "")
_modelo_padrao = "openai/gpt-oss-120b" if LLM_PROVEDOR == "api" else "qwen3:4b-instruct"
MODELO_LLM = os.getenv("LLM_MODEL", _modelo_padrao)
# Limiar de similaridade: abaixo dele, recusa sem chamar a IA (eval/calibrar_limiar.py).
# 0,85 foi calibrado para o Qwen3 4B local. Com o modelo por API, que recusa sozinho
# o que não está nos documentos, 0,82: nas 15 perguntas de calibração e nas 33 do
# desenvolvimento não bloqueia nenhuma respondível (0,85 bloqueava 2), e as 5 fora
# do escopo que passam a chegar ao modelo foram todas recusadas por ele.
LIMIAR_SIMILARIDADE = float(os.getenv("LIMIAR_SIMILARIDADE",
                                      "0.82" if LLM_PROVEDOR == "api" else "0.85"))
# Modelos de reserva (só na API): na Groq grátis cada modelo tem a sua cota de
# 200 mil tokens por dia (~50 respostas); quando a do principal acaba, a
# resposta sai pelo próximo da lista. LLM_MODELOS_RESERVA= (vazio) desliga.
MODELOS_RESERVA = os.getenv("LLM_MODELOS_RESERVA",
                            "qwen/qwen3.8-27b,openai/gpt-oss-20b" if LLM_PROVEDOR == "api"
                            else "").split(",")
MODELOS_RESERVA = [m.strip() for m in MODELOS_RESERVA if m.strip()]
# Expansão da pergunta antes da busca (reescrita com os termos das normas + um
# artigo imaginário que a responderia; ver llm.expandir_pergunta). No conjunto de
# desenvolvimento: recall de 25/33 para 28/33 com o gpt-oss-120b e 26/33 com o
# gpt-oss-20b; com o Qwen 4B local não ajudou (ele não conhece os termos).
# Desligada por padrão: o ganho é pequeno para 2 chamadas a mais por pergunta,
# que gastam a cota diária grátis da API e somam alguns segundos.
EXPANDIR_PERGUNTA = os.getenv("EXPANDIR_PERGUNTA", "0") == "1"
# Modelo da expansão: uma tarefa leve, e na API grátis cada modelo tem a sua
# cota diária de tokens; um modelo menor aqui poupa a cota de quem responde.
MODELO_EXPANSAO = os.getenv("LLM_MODELO_EXPANSAO",
                            "openai/gpt-oss-20b" if LLM_PROVEDOR == "api" else MODELO_LLM)

# --- Integração com o SUAP (ver suap.py) ------------------------------------
# Versão pública (site aberto a qualquer pessoa): mostra o aviso de protótipo,
# os botões de avaliação e o limite de perguntas, e desliga o login do SUAP,
# para ninguém digitar a senha num site que não é do IFPI.
VERSAO_PUBLICA = os.getenv("VERSAO_PUBLICA", "0") == "1"
PERGUNTAS_POR_SESSAO = int(os.getenv("PERGUNTAS_POR_SESSAO", "30"))
ARQUIVO_AVALIACOES = RAIZ / "logs" / "avaliacoes.jsonl"
# SUAP_HABILITADO=0 esconde o login na interface (o modo demonstração continua).
# Com a IA por API, a situação do aluno (faltas, notas, horas) vai junto com a
# pergunta para o serviço da IA; a interface avisa. A senha nunca vai: só o SUAP a recebe.
SUAP_HABILITADO = os.getenv("SUAP_HABILITADO", "0" if VERSAO_PUBLICA else "1") == "1"
SUAP_URL = os.getenv("SUAP_URL", "https://suap.ifpi.edu.br")
# Matrizes curriculares (módulo, carga horária e pré-requisitos), transcritas
# dos PPCs, para a previsão de conclusão. Por ora, só a de ADS.
PASTA_MATRIZES = RAIZ / "data" / "matrizes"
# Matriz -> PDF do PPC de onde foi transcrita. A ingestão também indexa a matriz,
# um trecho por módulo ("Módulo 1 (1º período): ..."): no PDF a tabela sai
# quebrada e a busca não acha "quais disciplinas tenho no 1º período".
MATRIZES_DOS_PPCS = {"ads_teresina_central_2022.csv": "res70_2022_ppc_ads.pdf"}
