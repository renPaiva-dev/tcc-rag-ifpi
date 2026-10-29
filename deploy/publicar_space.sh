#!/usr/bin/env bash
# Publica a versão pública no Hugging Face Spaces.
# Uso: deploy/publicar_space.sh SEU_USUARIO/assistente-ifpi
# Antes: crie o Space (tipo Docker) em huggingface.co/new-space, faça login com
# "uvx --from huggingface_hub hf auth login" e cadastre o segredo LLM_API_KEY
# (a chave do Gemini) nas configurações do Space (Settings > Variables and secrets).
set -euo pipefail
SPACE="${1:?informe o Space, ex.: renato/assistente-ifpi}"
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
PASTA="$(mktemp -d)"
trap 'rm -rf "$PASTA"' EXIT

# Só o necessário para rodar: código, PDFs oficiais, catálogo e matrizes
mkdir -p "$PASTA/data"
cp -r "$RAIZ/src" "$RAIZ/requirements.txt" "$RAIZ/.streamlit" "$PASTA/"
cp -r "$RAIZ/data/pdfs" "$RAIZ/data/documentos.csv" "$RAIZ/data/matrizes" "$PASTA/data/"
cp "$RAIZ/deploy/huggingface/Dockerfile" "$RAIZ/deploy/huggingface/README.md" "$PASTA/"
find "$PASTA" -name "__pycache__" -prune -exec rm -rf {} +

uvx --from huggingface_hub hf upload "$SPACE" "$PASTA" . --repo-type space \
    --commit-message "Atualiza o assistente"
echo "Publicado: https://huggingface.co/spaces/$SPACE"
