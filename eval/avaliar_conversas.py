"""
Memória de conversa: perguntas de seguimento ("e em POO?", "quem é o professor?").

Cada conversa tem duas perguntas. A segunda roda duas vezes: com memória (a
primeira troca vai junto e a pergunta é reescrita, ver llm.pergunta_completa) e
sem memória (sozinha, como antes). Mede:
  - reescrita certa: a pergunta reescrita traz os termos que a conversa deixou
    subentendidos (termos_esperados: grupos separados por ";", alternativas por "|");
  - valor certo: a resposta contém o valor esperado (regex em valor_esperado).
As notas (1, 0,5, 0) ficam em branco para julgamento, como em avaliar.py.

Uso:
    python eval/avaliar_conversas.py
"""

import csv
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
import ollama

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import config  # noqa: E402,F401
import suap  # noqa: E402
from answer import ErroLLM, responder  # noqa: E402

PASTA_EVAL = Path(__file__).resolve().parent
CURSO = "Tecnologia em Análise e Desenvolvimento de Sistemas (Teresina Central)"
COLUNAS = ["id", "perfil", "pergunta_1", "resposta_1", "pergunta_2", "pergunta_completa",
           "reescrita_certa", "resposta_com_memoria", "valor_com_memoria",
           "resposta_sem_memoria", "valor_sem_memoria", "nota_com_memoria",
           "nota_sem_memoria", "resposta_esperada"]


def com_retentativa(*args, **kwargs):
    """Se o Ollama cair (ex.: falta de memória) ou a API falhar, espera e refaz (como avaliar.py)."""
    for tentativa in range(3):
        try:
            return responder(*args, salvar_log=False, curso=CURSO, **kwargs)
        except (httpx.HTTPError, ollama.ResponseError, ConnectionError, SystemExit, ErroLLM) as erro:
            if tentativa == 2:
                raise
            print(f"    O modelo falhou ({type(erro).__name__}); tentando de novo em 15 s...",
                  flush=True)
            time.sleep(15)


def tem_termos(texto, termos):
    texto = suap._sem_acento(texto or "")
    return all(any(alt in texto for alt in grupo.split("|")) for grupo in termos.split(";"))


def tem_valor(texto, padrao):
    return bool(re.search(padrao, texto, flags=re.IGNORECASE)) if padrao else None


def main():
    with open(PASTA_EVAL / "conversas.csv", encoding="utf-8") as f:
        conversas = list(csv.DictReader(f))
    saida = PASTA_EVAL / "results" / f"conversas_{datetime.now():%Y%m%d_%H%M}.csv"
    with open(saida, "w", encoding="utf-8", newline="") as f:
        csv.DictWriter(f, fieldnames=COLUNAS).writeheader()
    for c in conversas:
        print(f"{c['id']}: {c['pergunta_1']} -> {c['pergunta_2']}", flush=True)
        aluno = suap.PERFIS_DEMO.get(c["perfil"])
        r1 = com_retentativa(c["pergunta_1"], aluno=aluno)
        com = com_retentativa(c["pergunta_2"], aluno=aluno,
                              anteriores=[(c["pergunta_1"], r1["resposta"])])
        sem = com_retentativa(c["pergunta_2"], aluno=aluno)
        completa = com["pergunta_completa"] or c["pergunta_2"]
        linha = {"id": c["id"], "perfil": c["perfil"], "pergunta_1": c["pergunta_1"],
                 "resposta_1": r1["resposta"], "pergunta_2": c["pergunta_2"],
                 "pergunta_completa": completa,
                 "reescrita_certa": "s" if tem_termos(completa, c["termos_esperados"]) else "n",
                 "resposta_com_memoria": com["resposta"],
                 "valor_com_memoria": {True: "s", False: "n", None: ""}[
                     tem_valor(com["resposta"], c["valor_esperado"])],
                 "resposta_sem_memoria": sem["resposta"],
                 "valor_sem_memoria": {True: "s", False: "n", None: ""}[
                     tem_valor(sem["resposta"], c["valor_esperado"])],
                 "nota_com_memoria": "", "nota_sem_memoria": "",
                 "resposta_esperada": c["resposta_esperada"]}
        with open(saida, "a", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, fieldnames=COLUNAS).writerow(linha)

    with open(saida, encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    n = len(linhas)
    print(f"\nPlanilha salva em {saida} (modelo: {config.MODELO_LLM})")
    print(f"Reescrita certa        {sum(l['reescrita_certa'] == 's' for l in linhas)}/{n}")
    print(f"Valor certo, com memória  {sum(l['valor_com_memoria'] == 's' for l in linhas)}/{n}")
    print(f"Valor certo, sem memória  {sum(l['valor_sem_memoria'] == 's' for l in linhas)}/{n}")


if __name__ == "__main__":
    main()
