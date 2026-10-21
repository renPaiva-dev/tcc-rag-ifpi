"""
Busca por similaridade: dada uma pergunta, encontra os trechos (chunks)
mais parecidos no ChromaDB.

Uso:
    python src/retrieve.py "posso trancar a matrícula no primeiro período?"
"""

import argparse
from functools import lru_cache

import config  # primeiro: ativa o modo offline do modelo, se já baixado

import chromadb
from sentence_transformers import SentenceTransformer


@lru_cache(maxsize=1)
def carregar_modelo():
    """Carrega o modelo de embeddings uma única vez (é lento para carregar)."""
    return SentenceTransformer(config.MODELO_EMBEDDINGS)


@lru_cache(maxsize=1)
def carregar_colecao():
    cliente = chromadb.PersistentClient(path=str(config.PASTA_CHROMA))
    return cliente.get_collection(config.NOME_COLECAO)


def rotulo_citacao(trecho):
    """
    Monta o rótulo de citação de um trecho, no formato pedido:
    [Documento, Art. X, p. Y]. Exemplos:
      [Organização Didática (RN 253/2025), Art. 114, p. 27]
      [Política de Assistência Estudantil - POLAE (RN 35/2021), Art. 6 do Anexo, p. 17]
      [PPC do Curso de Análise e Desenvolvimento de Sistemas (Resolução 70/2022), p. 62]
    """
    partes = [trecho["documento"]]
    if trecho["artigo"]:
        artigo = f"Art. {trecho['artigo']}"
        if trecho["parte"] != "Resolução" and not trecho["documento"].startswith("PPC"):
            artigo += f" do {trecho['parte']}"
        partes.append(artigo)
    partes.append(f"p. {trecho['pagina']}")
    return "[" + ", ".join(partes) + "]"


def buscar(pergunta, k=None):
    """
    Retorna os k trechos mais parecidos com a pergunta, do mais para o
    menos parecido. Cada trecho é um dicionário com os metadados, o texto
    e a "similaridade" (de 0 a 1; quanto maior, mais parecido).
    """
    k = k or config.TOP_K
    modelo = carregar_modelo()
    # O e5 espera o prefixo "query: " nas perguntas (e "passage: " nos textos)
    vetor = modelo.encode("query: " + pergunta, normalize_embeddings=True)

    resultado = carregar_colecao().query(
        query_embeddings=[vetor.tolist()], n_results=k,
        include=["documents", "metadatas", "distances"],
    )

    trechos = []
    for id_, texto, meta, distancia in zip(resultado["ids"][0], resultado["documents"][0],
                                           resultado["metadatas"][0], resultado["distances"][0]):
        # O Chroma devolve a DISTÂNCIA de cosseno; similaridade = 1 - distância
        trecho = {"id": id_, "texto": texto, "similaridade": round(1 - distancia, 4), **meta}
        trecho["citacao"] = rotulo_citacao(trecho)
        trechos.append(trecho)
    return trechos


def main():
    parser = argparse.ArgumentParser(description="Busca trechos parecidos com a pergunta.")
    parser.add_argument("pergunta")
    parser.add_argument("-k", type=int, default=config.TOP_K, help="quantos trechos trazer")
    args = parser.parse_args()

    for i, t in enumerate(buscar(args.pergunta, args.k), start=1):
        print("=" * 80)
        print(f"{i}. similaridade {t['similaridade']:.3f}  {t['citacao']}")
        print("-" * 80)
        print(t["texto"][:600] + ("..." if len(t["texto"]) > 600 else ""))


if __name__ == "__main__":
    main()
