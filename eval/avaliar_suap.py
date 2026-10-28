"""
Avalia as respostas sobre a situação do aluno (integração com o SUAP) usando
os alunos fictícios de suap.PERFIS_DEMO.

Aqui a resposta certa é calculável, então a correção é automática:
  - número certo: a resposta contém o valor esperado (expressão regular);
  - regra citada: a resposta cita o artigo da norma que fundamenta a conta;
  - recusa indevida: o assistente se recusou a responder.

Uso:
    python eval/avaliar_suap.py
"""

import csv
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import suap  # noqa: E402
from answer import responder  # noqa: E402

CURSO = "Tecnologia em Análise e Desenvolvimento de Sistemas (Teresina Central)"
ART_114 = "Organização Didática (RN 253/2025), Art. 114, p. 27"
ART_115 = "Organização Didática (RN 253/2025), Art. 115, p. 27"

# (perfil, pergunta, expressão que a resposta deve conter, regra que deve citar)
PERGUNTAS = [
    ("Aluna regular", "Quantas faltas ainda posso ter em Banco de Dados II?",
     r"\b7 faltas", ART_114),
    ("Aluna regular", "Quantas vezes ainda posso faltar em Programação Orientada a Objetos?",
     r"\b10 faltas", ART_114),
    ("Aluna regular", "Vou precisar fazer exame final em Programação Orientada a Objetos? "
     "Quanto preciso tirar?", r"5,5", ART_115),
    ("Aluna regular", "Já estou aprovada em Redes de Computadores?",
     r"aprovad", ART_114),
    ("Aluna regular", "Quantas horas complementares ainda me faltam?",
     r"\b36\b", None),
    ("Aluna regular", "Preciso fazer exame final de Banco de Dados II?",
     r"\bn[ãa]o\b", ART_114),
    ("Aluno em risco", "Quantas faltas ainda posso ter em Banco de Dados I?",
     r"\b1 falta\b", ART_114),
    ("Aluno em risco", "Quanto preciso tirar no exame final de Banco de Dados I?",
     r"6,5", ART_115),
    ("Aluno em risco", "Ainda posso fazer o exame final de Estrutura de Dados?",
     r"\bn[ãa]o\b", ART_115),
    ("Aluno em risco", "Vou passar em Sistemas Operacionais?",
     r"reprovad", ART_114),
    ("Aluno em risco", "Quantas faltas ainda posso ter em Programação Web I?",
     r"\b14 faltas", ART_114),
    ("Aluno em risco", "Quantas horas complementares ainda me faltam?",
     r"\b80\b", None),
]


def main():
    linhas = []
    for perfil, pergunta, esperado, regra in PERGUNTAS:
        r = responder(pergunta, salvar_log=False, curso=CURSO, aluno=suap.PERFIS_DEMO[perfil])
        linhas.append({
            "perfil": perfil, "pergunta": pergunta, "esperado": esperado,
            "regra_esperada": regra or "",
            "numero_certo": "s" if re.search(esperado, r["resposta"], re.IGNORECASE) else "n",
            "cita_regra": "" if not regra else ("s" if regra in r["citacoes"] else "n"),
            "recusou": "s" if r["recusou"] else "n",
            "tempo_ms": r["tempo_ms"], "resposta": r["resposta"],
        })
        print(f"[{linhas[-1]['numero_certo']}] {perfil}: {pergunta}", flush=True)

    saida = (Path(__file__).resolve().parent / "results" /
             f"avaliacao_suap_{datetime.now():%Y%m%d_%H%M}.csv")
    with open(saida, "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(linhas[0]))
        escritor.writeheader()
        escritor.writerows(linhas)

    n = len(linhas)
    com_regra = [l for l in linhas if l["regra_esperada"]]
    print(f"\nPlanilha salva em {saida}")
    print(f"Resultado certo     {sum(l['numero_certo'] == 's' for l in linhas)}/{n}")
    print(f"Cita a regra certa  {sum(l['cita_regra'] == 's' for l in com_regra)}/{len(com_regra)}")
    print(f"Recusa indevida     {sum(l['recusou'] == 's' for l in linhas)}/{n}")
    print(f"Tempo médio         {sum(l['tempo_ms'] for l in linhas) / n / 1000:.1f} s")


if __name__ == "__main__":
    main()
