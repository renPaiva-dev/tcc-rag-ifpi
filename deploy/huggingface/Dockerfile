# Versão pública do assistente no Hugging Face Spaces (CPU, sem placa de vídeo).
# O modelo de linguagem roda numa API (Gemini); a busca roda aqui mesmo, na CPU,
# com o reranker pequeno (o bge leva ~49 s por busca em 2 núcleos; o mmarco, ~4,5 s).
FROM python:3.12-slim

RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH
WORKDIR /home/user/app

COPY --chown=user requirements.txt .
# torch só para CPU: a versão com CUDA ocuparia vários GB à toa
RUN pip install --no-cache-dir torch==2.14.1 --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

COPY --chown=user . .

# A chave da API (LLM_API_KEY) é cadastrada como segredo nas configurações do Space
ENV VERSAO_PUBLICA=1 \
    LLM_PROVEDOR=api \
    LLM_API_URL=https://generativelanguage.googleapis.com/v1beta/openai \
    LLM_MODEL=gemini-3.6-flash \
    RERANKER=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1

# Baixa os modelos de busca (só a versão safetensors: os repositórios também
# trazem ONNX, OpenVINO e .bin, que somariam ~6 GB à toa) e monta o banco a
# partir dos PDFs oficiais
RUN HF_HUB_OFFLINE=0 python -c "\
from huggingface_hub import snapshot_download as d; \
s = ['*.json', '*.safetensors', 'sentencepiece.bpe.model', '1_Pooling/*']; \
x = ['onnx/*', 'openvino/*']; \
d('intfloat/multilingual-e5-small', local_dir='modelos/multilingual-e5-small', allow_patterns=s, ignore_patterns=x); \
d('cross-encoder/mmarco-mMiniLMv2-L12-H384-v1', local_dir='modelos/mmarco-mMiniLMv2-L12-H384-v1', allow_patterns=s, ignore_patterns=x)" \
 && python src/ingest.py

EXPOSE 7860
CMD ["streamlit", "run", "src/app.py", "--server.port", "7860", "--server.address", "0.0.0.0", "--server.headless", "true"]
