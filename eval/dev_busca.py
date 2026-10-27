"""
Compara configurações da busca (com e sem reranker) no conjunto de
DESENVOLVIMENTO (eval/dev.csv). É aqui que se escolhem os ajustes da busca;
as perguntas da avaliação final (eval/perguntas.csv) nunca são usadas para isso.

Mede só a busca (sem chamar o LLM): recall = o trecho esperado veio entre os
trechos que iriam para a IA.

Uso:
    python eval/dev_busca.py
    python eval/dev_busca.py "sem reranker" "bge-reranker-v2-m3"   # só algumas
"""

import csv
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import config  # noqa: E402
import retrieve  # noqa: E402

ARQUIVO_DEV = Path(__file__).resolve().parent / "dev.csv"

# (nome, reranker, candidatos, candidatos do PPC). Os resultados dependem do
# banco: com as perguntas geradas (gerar_perguntas.py) indexadas ou não.
CONFIGURACOES = [
    ("sem reranker", "", 20, 10),
    ("mmarco-mMiniLMv2", "mmarco-mMiniLMv2", 20, 10),
    ("bge-reranker-v2-m3", "bge-reranker-v2-m3", 20, 10),
    ("bge-reranker-v2-m3 (40 candidatos)", "bge-reranker-v2-m3", 40, 20),
]


def separar(texto):
    return {t.strip().strip("[]") for t in texto.split(";") if t.strip()}


def avaliar(nome, reranker, candidatos, candidatos_ppc, perguntas):
    config.MODELO_RERANKER = str(config.RAIZ / "modelos" / reranker) if reranker else ""
    config.CANDIDATOS, config.CANDIDATOS_PPC = candidatos, candidatos_ppc
    retrieve.carregar_reranker.cache_clear()
    retrieve.buscar("aquecimento", curso=perguntas[0]["curso"])  # carrega os modelos

    acertos, falhas, inicio = 0, [], time.perf_counter()
    for p in perguntas:
        trechos = retrieve.buscar(p["pergunta"], curso=p["curso"] or None)
        if separar(p["trechos_esperados"]) & {t["citacao"].strip("[]") for t in trechos}:
            acertos += 1
        else:
            falhas.append(p["id"])
    ms = (time.perf_counter() - inicio) * 1000 / len(perguntas)
    print(f"{nome:38} recall {acertos:2}/{len(perguntas)}  {ms:6.0f} ms/pergunta"
          f"  falhas: {' '.join(falhas) or '-'}")


def main():
    with open(ARQUIVO_DEV, encoding="utf-8") as f:
        perguntas = list(csv.DictReader(f))
    escolhidas = sys.argv[1:]  # nomes das configurações; sem nada, roda todas
    for configuracao in CONFIGURACOES:
        if not escolhidas or configuracao[0] in escolhidas:
            avaliar(*configuracao, perguntas)


if __name__ == "__main__":
    main()
