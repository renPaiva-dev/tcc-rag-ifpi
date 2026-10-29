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
import torch
from sentence_transformers import CrossEncoder, SentenceTransformer

from ingest import normalizar_campus


@lru_cache(maxsize=1)
def carregar_modelo():
    """Carrega o modelo de embeddings uma única vez (é lento para carregar)."""
    return SentenceTransformer(config.MODELO_EMBEDDINGS)


@lru_cache(maxsize=1)
def carregar_reranker():
    """Carrega o reranker (cross-encoder), se configurado. Na GPU, em meia precisão."""
    if not config.MODELO_RERANKER:
        return None
    gpu = torch.cuda.is_available()
    return CrossEncoder(config.MODELO_RERANKER, max_length=512,
                        model_kwargs={"torch_dtype": torch.float16 if gpu else torch.float32})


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


def cursos_disponiveis():
    """Lista dos cursos que têm PPC no banco, no formato 'Curso (Campus)'."""
    metadados = carregar_colecao().get(where={"curso": {"$ne": ""}}, include=["metadatas"])
    return sorted({m["curso"] for m in metadados["metadatas"]})


@lru_cache(maxsize=1)
def campi_disponiveis():
    """Campi com linhas próprias em tabelas (ex.: calendário), já normalizados."""
    metadados = carregar_colecao().get(where={"campus": {"$ne": ""}}, include=["metadatas"])
    return sorted({m["campus"] for m in metadados["metadatas"]})


def buscar(pergunta, k=None, curso=None):
    """
    Retorna os trechos mais parecidos com a pergunta, do mais para o menos
    parecido. Cada trecho é um dicionário com os metadados, o texto e a
    "similaridade" (de 0 a 1; quanto maior, mais parecido).

    Sempre traz os k melhores trechos das normas gerais (valem para todos os
    cursos). Com `curso` ('Curso (Campus)'), traz também os TOP_K_PPC melhores
    do PPC desse curso, em vagas reservadas: as normas gerais muitas vezes só
    remetem ao PPC ("conforme o PPC do curso"), e sem as vagas o trecho do PPC
    com o número certo perde para o da norma geral. Sem curso, nenhum PPC
    entra; o PPC de um curso nunca responde pela regra de outro.
    """
    k = k or config.TOP_K
    modelo = carregar_modelo()
    # O e5 espera o prefixo "query: " nas perguntas (e "passage: " nos textos)
    vetor = modelo.encode("query: " + pergunta, normalize_embeddings=True)
    reranker = carregar_reranker()

    def melhores(n, n_candidatos, filtro):
        if not reranker:
            return _consultar(vetor, n, filtro)
        return reordenar(reranker, pergunta, _consultar(vetor, n_candidatos, filtro))[:n]

    # Normas gerais; linhas de tabela de outro campus (ex.: calendário) ficam de fora
    # (o campus citado na pergunta, se houver; senão, o do curso do aluno)
    filtro = {"curso": ""}
    citados = [c for c in campi_disponiveis() if c in normalizar_campus(pergunta)]
    if not citados and curso and "(" in curso:
        citados = [normalizar_campus(curso.rsplit("(", 1)[1].rstrip(")"))]
    if citados:
        filtro = {"$and": [{"curso": ""}, {"campus": {"$in": ["", *citados]}}]}
    trechos = melhores(k, config.CANDIDATOS, filtro)
    if curso:
        trechos += melhores(config.TOP_K_PPC, config.CANDIDATOS_PPC, {"curso": curso})
    chave = "relevancia" if reranker else "similaridade"
    return sorted(trechos, key=lambda t: t[chave], reverse=True)


def trechos_dos_artigos(arquivo, artigos):
    """Trechos de artigos específicos de um documento (ex.: as regras usadas nas contas)."""
    resultado = carregar_colecao().get(
        where={"$and": [{"arquivo": arquivo}, {"artigo": {"$in": artigos}}]},
        include=["documents", "metadatas"])
    trechos = []
    for id_, texto, meta in zip(resultado["ids"], resultado["documents"], resultado["metadatas"]):
        trecho = {"id": id_, "texto": texto, "similaridade": 1.0, "relevancia": 1.0, **meta}
        trecho["citacao"] = rotulo_citacao(trecho)
        trechos.append(trecho)
    return trechos


def reordenar(reranker, pergunta, trechos):
    """
    O cross-encoder lê a pergunta e cada trecho juntos e dá uma nota de
    relevância. É mais preciso que comparar embeddings, mas lento demais para
    o banco inteiro; por isso só reordena os candidatos que a busca trouxe.
    """
    notas = reranker.predict([(pergunta, t["texto"]) for t in trechos])
    for t, nota in zip(trechos, notas):
        t["relevancia"] = round(float(nota), 4)
    return sorted(trechos, key=lambda t: t["relevancia"], reverse=True)


def _consultar(vetor, n, filtro):
    resultado = carregar_colecao().query(
        query_embeddings=[vetor.tolist()], n_results=n, where=filtro,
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
    parser.add_argument("--curso", help="inclui o PPC deste curso, ex.: 'Tecnologia em "
                                        "Análise e Desenvolvimento de Sistemas (Teresina Central)'")
    args = parser.parse_args()

    for i, t in enumerate(buscar(args.pergunta, args.k, args.curso), start=1):
        print("=" * 80)
        print(f"{i}. similaridade {t['similaridade']:.3f}  {t['citacao']}")
        print("-" * 80)
        print(t["texto"][:600] + ("..." if len(t["texto"]) > 600 else ""))


if __name__ == "__main__":
    main()
