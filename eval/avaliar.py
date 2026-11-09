"""
Avaliação do assistente com o conjunto de perguntas de eval/perguntas.csv.

Etapa 1 — rodar as perguntas (com RAG e sem RAG) e gerar a planilha:
    python eval/avaliar.py
    python eval/avaliar.py --modo rag --limite 5     (teste rápido)
    python eval/avaliar.py --continuar eval/results/avaliacao_<data>.csv  (retoma)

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
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
import ollama

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import config  # noqa: E402  (precisa vir antes do answer/retrieve)
from answer import ErroLLM, responder, responder_sem_rag  # noqa: E402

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


def chave_citacao(rotulo):
    """
    Identifica a fonte de uma citação pela norma + artigo (ou + página, nos PPCs),
    sem exigir o texto exato: a IA às vezes abrevia o nome do documento
    ("Regulamento de Estágio (RN 96/2021)") ou acrescenta o parágrafo
    ("Art. 28, § 4º"), e isso continua sendo a citação certa.
    """
    norma = re.search(r"\((?:RN|Resolução)\s*([\d/]+)\)", rotulo)
    artigo = re.search(r"Art\.\s*(\d+)", rotulo)
    pagina = re.search(r"p\.\s*(\d+)", rotulo)
    if not norma:
        return rotulo
    return (norma.group(1), f"art{artigo.group(1)}" if artigo else
            f"p{pagina.group(1) if pagina else ''}")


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
        linha["citacao_correta"] = int(bool({chave_citacao(e) for e in esperados}
                                            & {chave_citacao(c) for c in r["citacoes"]}))
    # Recusa em pergunta fora do escopo é o comportamento certo: já recebe nota 1
    if not respondivel and r["recusou"]:
        linha["nota"], linha["alucinou"] = 1, "n"
    return linha


def avaliar_com_retentativa(p, modo, tentativas=3):
    """
    Se o Ollama cair no meio (ex.: falta de memória), o serviço reinicia sozinho
    em alguns segundos; esperamos e refazemos a mesma pergunta. O tempo medido
    é o da tentativa que deu certo.
    """
    for tentativa in range(1, tentativas + 1):
        try:
            return avaliar_pergunta(p, modo)
        # chamar_llm transforma "Ollama fora do ar" em SystemExit; aqui queremos tentar de novo
        except (httpx.HTTPError, ollama.ResponseError, ConnectionError, SystemExit,
                ErroLLM) as erro:
            if tentativa == tentativas:
                raise
            print(f"    O modelo falhou ({type(erro).__name__}); tentando de novo em 15 s...",
                  flush=True)
            time.sleep(15)


def rodar(modos, limite, continuar=None, arquivo=ARQUIVO_PERGUNTAS):
    with open(arquivo, encoding="utf-8") as f:
        perguntas = list(csv.DictReader(f))[:limite]

    PASTA_RESULTADOS.mkdir(exist_ok=True)
    if continuar:
        # Retoma uma rodada interrompida: pula as perguntas que já estão na planilha
        saida = Path(continuar)
        with open(saida, encoding="utf-8") as f:
            feitas = {(l["id"], l["modo"]) for l in csv.DictReader(f)}
    else:
        prefixo = "avaliacao" if Path(arquivo) == ARQUIVO_PERGUNTAS else Path(arquivo).stem
        saida = PASTA_RESULTADOS / f"{prefixo}_{datetime.now():%Y%m%d_%H%M}.csv"
        feitas = set()
        with open(saida, "w", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, fieldnames=COLUNAS).writeheader()

    for modo in modos:
        for i, p in enumerate(perguntas, start=1):
            if (p["id"], modo) in feitas:
                continue
            print(f"[{modo}] {i}/{len(perguntas)}  {p['pergunta'][:70]}", flush=True)
            linha = avaliar_com_retentativa(p, modo)
            # Grava cada linha assim que sai: uma queda não perde o que já foi feito
            with open(saida, "a", encoding="utf-8", newline="") as f:
                csv.DictWriter(f, fieldnames=COLUNAS).writerow(linha)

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
    parser.add_argument("--continuar", metavar="CSV", help="retoma uma rodada interrompida")
    parser.add_argument("--perguntas", metavar="CSV", default=ARQUIVO_PERGUNTAS,
                        help="outro conjunto de perguntas (ex.: eval/perguntas_calendario_ppc.csv)")
    args = parser.parse_args()

    if args.resumo:
        resumir(args.resumo)
    else:
        rodar(["rag", "sem_rag"] if args.modo == "ambos" else [args.modo], args.limite,
              args.continuar, args.perguntas)


if __name__ == "__main__":
    main()
