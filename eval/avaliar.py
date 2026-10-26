"""
Avaliação do assistente com o conjunto de perguntas de eval/perguntas.csv.

Etapa 1 — rodar as perguntas (com RAG e sem RAG) e gerar a planilha:
    python eval/avaliar.py
    python eval/avaliar.py --modo rag --limite 5     (teste rápido)

  Gera eval/results/avaliacao_<data>.csv. As métricas objetivas já saem
  calculadas (recall da busca, citação correta, recusas). Duas colunas ficam em
  branco para julgamento humano:
    nota      -> 1 (correta), 0,5 (parcial) ou 0 (errada)
    alucinou  -> s ou n (a resposta afirma algo que não está nas normas)

Etapa 2 — depois de preencher a planilha, calcular o resumo:
    python eval/avaliar.py --resumo eval/results/avaliacao_<data>.csv

Importante: nenhuma pergunta daqui pode ser usada para ajustar o sistema
(prompt, limiar, busca); senão o resultado deixa de valer.
"""

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import config  # noqa: E402  (precisa vir antes do answer/retrieve)
from answer import responder, responder_sem_rag  # noqa: E402

PASTA_EVAL = Path(__file__).resolve().parent
ARQUIVO_PERGUNTAS = PASTA_EVAL / "perguntas.csv"
PASTA_RESULTADOS = PASTA_EVAL / "results"

COLUNAS = ["id", "modo", "tipo", "tema", "dificuldade", "curso", "pergunta", "resposta_esperada",
           "trechos_esperados", "resposta", "citacoes", "trechos_recuperados",
           "recall_busca", "citacao_correta", "recusou", "motivo_recusa", "tempo_ms",
           "nota", "alucinou", "comentario"]


def separar(texto):
    """'[A] ; [B]' -> ['A', 'B'] (rótulos sem colchetes)."""
    return [t.strip().strip("[]") for t in texto.split(";") if t.strip()]


def avaliar_pergunta(p, modo):
    if modo == "rag":
        # Coluna 'curso': o curso que o aluno escolheu na tela (inclui o PPC dele)
        r = responder(p["pergunta"], salvar_log=False, curso=p.get("curso") or None)
    else:
        r = responder_sem_rag(p["pergunta"], salvar_log=False)
    esperados = set(separar(p["trechos_esperados"]))
    recuperados = [f["citacao"].strip("[]") for f in r["fontes"]]
    respondivel = p["tipo"] == "respondivel"

    linha = {c: p.get(c, "") for c in COLUNAS}
    linha.update({
        "modo": modo,
        "resposta": r["resposta"],
        "citacoes": " ; ".join(r["citacoes"]),
        "trechos_recuperados": " ; ".join(recuperados),
        "recusou": "s" if r["recusou"] else "n",
        "motivo_recusa": r["motivo_recusa"] or "",
        "tempo_ms": r["tempo_ms"],
    })
    # Métricas de busca e citação só fazem sentido no modo RAG e para perguntas respondíveis
    if modo == "rag" and respondivel:
        linha["recall_busca"] = int(bool(esperados & set(recuperados)))
        linha["citacao_correta"] = int(bool(esperados & set(r["citacoes"])))
    # Recusa em pergunta fora do escopo é o comportamento certo: já recebe nota 1
    if not respondivel and r["recusou"]:
        linha["nota"], linha["alucinou"] = 1, "n"
    return linha


def rodar(modos, limite):
    with open(ARQUIVO_PERGUNTAS, encoding="utf-8") as f:
        perguntas = list(csv.DictReader(f))[:limite]

    PASTA_RESULTADOS.mkdir(exist_ok=True)
    saida = PASTA_RESULTADOS / f"avaliacao_{datetime.now():%Y%m%d_%H%M}.csv"
    linhas = []
    for modo in modos:
        for i, p in enumerate(perguntas, start=1):
            print(f"[{modo}] {i}/{len(perguntas)}  {p['pergunta'][:70]}", flush=True)
            linhas.append(avaliar_pergunta(p, modo))

    with open(saida, "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=COLUNAS)
        escritor.writeheader()
        escritor.writerows(linhas)
    print(f"\nPlanilha salva em {saida} (modelo: {config.MODELO_LLM})")
    resumir(saida)


def media(valores):
    valores = [float(str(v).replace(",", ".")) for v in valores if str(v).strip() != ""]
    return (sum(valores) / len(valores), len(valores)) if valores else (None, 0)


def fmt(valor_n, total=None):
    valor, n = valor_n
    if valor is None:
        return "—"
    return f"{valor:6.1%}  (n={n}{'' if total is None or n == total else f' de {total}'})"


def resumir(arquivo):
    with open(arquivo, encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))

    for modo in ("rag", "sem_rag"):
        grupo = [l for l in linhas if l["modo"] == modo]
        if not grupo:
            continue
        resp = [l for l in grupo if l["tipo"] == "respondivel"]
        fora = [l for l in grupo if l["tipo"] != "respondivel"]
        print(f"\n=== {modo.upper()} ({len(grupo)} perguntas) ===")
        print(f"Acurácia (respondíveis)          {fmt(media(l['nota'] for l in resp), len(resp))}")
        print(f"Taxa de alucinação (todas)       "
              f"{fmt(media(int(l['alucinou'] == 's') for l in grupo if l['alucinou']), len(grupo))}")
        if modo == "rag":
            print(f"Recall da busca (4 + 2 do PPC)   {fmt(media(l['recall_busca'] for l in resp))}")
            print(f"Citação correta                  {fmt(media(l['citacao_correta'] for l in resp))}")
            print(f"Recusa indevida (respondíveis)   {fmt(media(int(l['recusou'] == 's') for l in resp))}")
            print(f"Recusa correta (fora do escopo)  {fmt(media(int(l['recusou'] == 's') for l in fora))}")
        print(f"Tempo médio                      {media(l['tempo_ms'] for l in grupo)[0] / 1000:.1f} s")

    pendentes = sum(1 for l in linhas if not l["nota"].strip())
    if pendentes:
        print(f"\nFaltam {pendentes} notas para julgar na planilha (colunas 'nota' e 'alucinou').")


def main():
    parser = argparse.ArgumentParser(description="Avalia o assistente com eval/perguntas.csv.")
    parser.add_argument("--modo", choices=["rag", "sem_rag", "ambos"], default="ambos")
    parser.add_argument("--limite", type=int, help="usa só as N primeiras perguntas (teste)")
    parser.add_argument("--resumo", metavar="CSV", help="só calcula o resumo de uma planilha já julgada")
    args = parser.parse_args()

    if args.resumo:
        resumir(args.resumo)
    else:
        rodar(["rag", "sem_rag"] if args.modo == "ambos" else [args.modo], args.limite)


if __name__ == "__main__":
    main()
