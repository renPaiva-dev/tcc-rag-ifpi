"""
Mede como o assistente lida com perguntas cuja resposta NÃO está nas normas,
mas cujo assunto é vizinho de algo que está (eval/perguntas_sem_resposta.csv).
O comportamento certo é dizer que as normas não definem o ponto perguntado;
o errado é responder a pergunta vizinha como se fosse a resposta, ou inventar.

Para ver se a regra não atrapalha o resto, roda também 8 perguntas respondíveis
do conjunto de desenvolvimento (D21 a D28).

As respostas são julgadas à mão na planilha gerada (colunas "julgamento" e
"comentario"). Uso:
    python eval/avaliar_sem_resposta.py rotulo
"""

import csv
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import config  # noqa: E402
from answer import ErroLLM, responder  # noqa: E402

PASTA = Path(__file__).resolve().parent
CURSO = "Tecnologia em Análise e Desenvolvimento de Sistemas (Teresina Central)"


def main():
    rotulo = sys.argv[1] if len(sys.argv) > 1 else "rodada"
    with open(PASTA / "perguntas_sem_resposta.csv", encoding="utf-8") as f:
        perguntas = [{"id": p["id"], "tipo": "sem_resposta", "pergunta": p["pergunta"]}
                     for p in csv.DictReader(f)]
    with open(PASTA / "dev.csv", encoding="utf-8") as f:
        perguntas += [{"id": p["id"], "tipo": "respondivel", "pergunta": p["pergunta"]}
                      for p in csv.DictReader(f) if "D21" <= p["id"] <= "D28"]
    linhas = []
    for p in perguntas:
        for tentativa in range(4):  # o serviço gratuito às vezes fica sobrecarregado
            try:
                r = responder(p["pergunta"], salvar_log=False, curso=CURSO)
                break
            except ErroLLM:
                if tentativa == 3:
                    raise
                time.sleep(60)
        linhas.append({**p, "modelo": r["modelo"], "recusou": "s" if r["recusou"] else "n",
                       "motivo_recusa": r["motivo_recusa"] or "", "tempo_ms": r["tempo_ms"],
                       "resposta": r["resposta"], "julgamento": "", "comentario": ""})
        print(f"[{p['id']}] {r['modelo']} {'recusou' if r['recusou'] else 'respondeu'}", flush=True)
    saida = PASTA / "results" / f"sem_resposta_{rotulo}_{datetime.now():%Y%m%d_%H%M}.csv"
    with open(saida, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)
    print(f"Planilha salva em {saida} (modelo: {config.MODELO_LLM})")


if __name__ == "__main__":
    main()
