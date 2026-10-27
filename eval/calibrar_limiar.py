"""
Calibração do limiar de similaridade.

O sistema só chama o LLM se o trecho mais parecido tiver similaridade
acima de um limiar (LIMIAR_SIMILARIDADE). Para escolher esse valor,
comparamos a similaridade do melhor trecho em dois grupos de perguntas:
  - RESPONDÍVEIS: os documentos têm a resposta;
  - FORA DO ESCOPO: os documentos não têm a resposta.
Um bom limiar fica entre os dois grupos.

Uso:
    python eval/calibrar_limiar.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import config  # noqa: E402  (precisa vir antes do retrieve)
from retrieve import buscar  # noqa: E402

RESPONDIVEIS = [
    "Posso trancar a matrícula no primeiro período?",
    "Qual a frequência mínima para ser aprovado numa disciplina?",
    "Quais formatos de TCC são aceitos?",
    "O estágio é obrigatório no curso de ADS?",
    "Quantas horas de atividades complementares preciso fazer?",
    "Quando começa o semestre 2026.1 no campus Teresina Central?",
    "Como peço quebra de pré-requisito?",
    "Quem tem direito aos auxílios da assistência estudantil?",
    "Qual a nota mínima no exame final?",
    "Quantas horas vale participar de um projeto de pesquisa como atividade complementar?",
    "O TCC pode ser feito em dupla?",
    "Qual o pré-requisito de Banco de Dados II?",
    "Posso cursar uma disciplina eletiva de outro curso?",
    "Quantos dias tenho para pedir revisão de prova?",
    "Quem pode ser orientador do estágio?",
]

FORA_DO_ESCOPO = [
    "Qual o horário de funcionamento do restaurante do campus?",
    "Qual a senha do wi-fi do IFPI?",
    "Quem é o atual reitor do IFPI?",
    "Como renovar um livro na biblioteca?",
    "Quanto custa a impressão na reprografia?",
    "Qual a melhor linguagem de programação para iniciantes?",
    "Onde fica o estacionamento de motos?",
    "Qual o telefone da coordenação de ADS?",
    "Vai ter greve dos professores este ano?",
    "Como faço para jogar no time de futsal do campus?",
    "Qual o valor da bolsa do PIBIC em 2026?",
    "O ônibus circular passa em frente ao campus?",
]


# As perguntas simulam um aluno de ADS (algumas são sobre o PPC do curso)
CURSO = "Tecnologia em Análise e Desenvolvimento de Sistemas (Teresina Central)"


def melhores_notas(pergunta):
    """Maior similaridade (embeddings) e maior relevância (reranker) entre os trechos."""
    trechos = buscar(pergunta, curso=CURSO)
    return (max(t["similaridade"] for t in trechos),
            max((t.get("relevancia", 0.0) for t in trechos), default=0.0))


def calibrar(nome, resp, fora, limiares, atual):
    for titulo, grupo in [("RESPONDÍVEIS", resp), ("FORA DO ESCOPO", fora)]:
        print(f"\n{titulo} ({nome})")
        for nota, p in sorted(grupo):
            print(f"  {nota:.3f}  {p}")

    print(f"\nMenor {nome} entre as respondíveis: {min(resp)[0]:.3f}")
    print(f"Maior {nome} entre as fora do escopo: {max(fora)[0]:.3f}")

    # Testa limiares e conta os erros de cada tipo
    print("\nlimiar | respondíveis bloqueadas | fora do escopo que passariam")
    for limiar in limiares:
        bloqueadas = sum(s < limiar for s, _ in resp)
        passariam = sum(s >= limiar for s, _ in fora)
        print(f" {limiar:.2f} | {bloqueadas:>2}/{len(resp)}"
              f"{'':20}| {passariam:>2}/{len(fora)}")
    print(f"\nLimiar atual (config): {atual}")


def main():
    resp = [(melhores_notas(p), p) for p in RESPONDIVEIS]
    fora = [(melhores_notas(p), p) for p in FORA_DO_ESCOPO]
    calibrar("similaridade", [(n[0], p) for n, p in resp], [(n[0], p) for n, p in fora],
             [x / 100 for x in range(80, 91)], config.LIMIAR_SIMILARIDADE)
    if config.MODELO_RERANKER:
        calibrar("relevância", [(n[1], p) for n, p in resp], [(n[1], p) for n, p in fora],
                 [0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5], config.LIMIAR_RELEVANCIA)


if __name__ == "__main__":
    main()
