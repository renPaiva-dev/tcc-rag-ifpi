"""
Geração da resposta: busca os trechos, monta o prompt, chama o LLM (Ollama)
e devolve a resposta com as fontes.

Uso:
    python src/answer.py "posso trancar a matrícula no primeiro período?"
    python src/answer.py "posso trancar a matrícula no primeiro período?" --sem-rag
"""

import argparse
import json
import re
import time
from datetime import datetime

import config  # primeiro: ativa o modo offline do modelo, se já baixado


import suap
import llm
from llm import ErroLLM, chamar_llm  # noqa: F401 (ErroLLM é usado pela interface)
from retrieve import buscar, trechos_dos_artigos

# Frase fixa de recusa. Ser sempre a mesma permite contar, na avaliação,
# quantas vezes o sistema se recusou a responder.
FRASE_RECUSA = "Não encontrei essa informação nos documentos oficiais que consultei."
ORIENTACAO_RECUSA = ("Procure a Coordenação do seu curso ou a CORES do campus "
                     "para confirmar.")
DIAS_DA_SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
                  "sexta-feira", "sábado", "domingo"]

# Recusa de pergunta pessoal: o que falta não está nas normas, e sim fora do que a
# API do SUAP entrega (ex.: pedidos de atividades complementares, requerimentos)
ORIENTACAO_RECUSA_SUAP = ("Do SUAP, o assistente recebe as disciplinas do período (faltas, "
                          "notas, horário, sala, professores, aulas e materiais), as próximas "
                          "avaliações, os trabalhos das turmas virtuais, o histórico e as horas que faltam para concluir o curso. "
                          "Pedidos, requerimentos e outros dados você consulta direto no SUAP.")

PROMPT_RAG = f"""Você é o assistente acadêmico do IFPI (Instituto Federal do Piauí) e responde \
dúvidas de alunos de graduação (cursos superiores) sobre as normas da instituição.

Regras:
1. Responda SOMENTE com base nos trechos de documentos fornecidos. Não use conhecimento próprio.
2. Se os trechos não bastarem para responder, diga exatamente: "{FRASE_RECUSA}" e nada mais.
3. Depois de cada afirmação, cite a fonte copiando o rótulo entre colchetes que aparece antes \
do trecho, por exemplo [Organização Didática (RN 253/2025), Art. 54, p. 17].
4. Nunca invente prazos, valores, percentuais ou números de artigo.
5. Use linguagem simples e direta, falando com o aluno ("você"). Seja breve: no máximo 150 palavras.
6. Responda exatamente o que foi perguntado. Se os trechos tratam do assunto, mas nenhum \
responde ao ponto exato da pergunta, diga a frase da regra 2. Não tire conclusões do que a \
norma deixa de dizer (por exemplo, "não proíbe, então pode") e não responda a uma pergunta \
parecida no lugar da que foi feita."""

# Com o aluno conectado ao SUAP, a mensagem traz também a situação dele
PROMPT_RAG_ALUNO = PROMPT_RAG.replace(
    "1. Responda SOMENTE com base nos trechos de documentos fornecidos.",
    "1. Responda SOMENTE com base nos trechos de documentos fornecidos e na situação do "
    "aluno.") + """
7. A "Situação do aluno" vem do boletim dele no SUAP, com as contas já feitas pelo \
sistema. Se a pergunta for sobre a situação dele, use esses números exatamente como \
estão (não refaça contas), diga que vêm do boletim no SUAP e, se algum trecho trouxer \
a regra que se aplica, cite-o com o rótulo.
8. Nunca afirme datas, previsões ou conclusões sobre a situação do aluno que não estejam \
escritas na "Situação do aluno". Se a pergunta pedir algo que não está lá, diga o que os \
dados mostram e que o sistema não consegue calcular o resto.
9. Se a pergunta for sobre a situação do aluno (notas, faltas, avaliações, trabalhos, \
horários, histórico), não use a frase da regra 2: responda com o que a "Situação do aluno" \
mostra. Você pode comparar e ordenar os números que estão lá (por exemplo, dizer em qual \
disciplina a média é maior). Se o dado pedido não estiver lá, diga isso em uma frase e diga \
o que os dados mostram."""

PROMPT_SEM_RAG = """Você é o assistente acadêmico do IFPI (Instituto Federal do Piauí) e responde \
dúvidas de alunos sobre as normas da instituição.

Regras:
1. Quando possível, cite a norma (documento e artigo) em que a resposta se baseia, entre colchetes.
2. Se não souber a resposta, diga que não sabe.
3. Use linguagem simples e direta, falando com o aluno ("você"). Seja breve: no máximo 150 palavras."""


def extrair_citacoes(resposta):
    """Lista os rótulos [..] citados na resposta (usado na avaliação)."""
    return list(dict.fromkeys(re.findall(r"\[([^\[\]]+)\]", resposta)))


def modelo_que_respondeu():
    """O modelo da última chamada (pode ser um de reserva, ver llm.py)."""
    modelo = llm.ultimo_modelo or config.MODELO_LLM
    llm.ultimo_modelo = None
    return modelo


def corrigir_rotulos(resposta, trechos):
    """
    A IA às vezes copia o rótulo errado: com outra página ("Art. 114, p. 17"
    em vez de p. 27) ou trocando a página pelo parágrafo ("Art. 115, § 1º").
    Se o documento e o artigo batem com um único trecho recebido, troca pelo
    rótulo exato desse trecho.
    """
    rotulos = {t["citacao"].strip("[]") for t in trechos}

    def chave(rotulo):
        artigo = re.search(r"Art\. (\d+)", rotulo)
        return rotulo.split(", ")[0], artigo.group(1) if artigo else None

    for citacao in extrair_citacoes(resposta):
        if citacao in rotulos or chave(citacao)[1] is None:
            continue
        iguais = [r for r in rotulos if chave(r) == chave(citacao)]
        if len(iguais) == 1:
            resposta = resposta.replace(f"[{citacao}]", f"[{iguais[0]}]")
    # Rótulo sem página não é de documento: é a IA citando os dados do SUAP
    # ("[Situação do aluno]", "[Turmas do período]"); a resposta já diz que vêm de lá
    for citacao in extrair_citacoes(resposta):
        if not re.search(r"p\. \d|Art\. \d", citacao):
            resposta = resposta.replace(f" [{citacao}]", "").replace(f"[{citacao}]", "")
    return resposta


def registrar(resultado):
    """Acrescenta a interação em logs/interacoes.jsonl (uma linha JSON por interação)."""
    config.ARQUIVO_LOG.parent.mkdir(parents=True, exist_ok=True)
    registro = {"timestamp": datetime.now().isoformat(timespec="seconds"), **resultado}
    with open(config.ARQUIVO_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")


def responder(pergunta, salvar_log=True, ao_receber=None, curso=None, aluno=None,
              anteriores=None):
    """
    Modo RAG: busca os trechos e responde com base neles. `ao_receber`: ver chamar_llm.
    `curso` ('Curso (Campus)'): inclui o PPC desse curso na busca (ver buscar).
    `aluno` (de suap.carregar_aluno ou suap.PERFIS_DEMO): inclui a situação do
    aluno, para perguntas como "quantas faltas ainda posso ter em BD II?".
    `anteriores` ([(pergunta, resposta)], as últimas da conversa): memória de
    conversa; uma pergunta de seguimento ("e em BD I?") é reescrita para se
    entender sozinha antes da busca (ver llm.pergunta_completa).

    Retorna um dicionário com: pergunta, curso, modo, modelo, resposta, recusou,
    motivo_recusa, fontes, citacoes, chunks_recuperados e tempo_ms.
    """
    inicio = time.perf_counter()
    disciplinas = [d["nome"] for d in aluno["disciplinas"]] if aluno else ()
    original, pergunta = pergunta, llm.pergunta_completa(pergunta, anteriores, disciplinas)
    trechos = buscar(pergunta, curso=curso)
    melhor = max((t["similaridade"] for t in trechos), default=0.0)

    # Pergunta sobre a situação do aluno pode ser respondida pelos dados do SUAP
    # mesmo sem um trecho muito parecido; as outras passam pela barreira
    pessoal = aluno is not None and suap.pergunta_pessoal(pergunta, aluno)
    if pessoal:
        # As regras usadas nas contas (frequência e exame final) entram sempre
        ids = {t["id"] for t in trechos}
        for arquivo, artigos in suap.regras_da_pergunta(pergunta):
            trechos += [t for t in trechos_dos_artigos(arquivo, artigos) if t["id"] not in ids]

    if melhor < config.LIMIAR_SIMILARIDADE and not pessoal:
        # Primeira barreira: nada parecido o bastante. Não chamamos o LLM,
        # assim ele não tem chance de inventar uma resposta.
        resposta, motivo = f"{FRASE_RECUSA} {ORIENTACAO_RECUSA}", "limiar"
    else:
        contexto = "\n\n".join(f"{t['citacao']}\n{t['texto']}" for t in trechos)
        # A situação do aluno só entra nas perguntas sobre ela: numa pergunta geral
        # ("posso trancar no primeiro período?"), o modelo aplicava os dados do SUAP
        # sem necessidade e tirava conclusões erradas sobre o aluno
        situacao = f"Situação do aluno:\n{suap.resumo(aluno, pergunta)}\n\n" if pessoal else ""
        mensagem = (f"Trechos dos documentos:\n\n{contexto}\n\n{situacao}"
                    f"Data de hoje: {datetime.now():%d/%m/%Y}, "
                    f"{DIAS_DA_SEMANA[datetime.now().weekday()]} (para saber o que já "
                    f"passou e o que ainda vem)\n"
                    f"Curso do aluno: {curso or 'não informado'}\n"
                    f"Pergunta do aluno: {pergunta}")
        resposta = chamar_llm(PROMPT_RAG_ALUNO if pessoal else PROMPT_RAG, mensagem, ao_receber)
        if pessoal:
            resposta = corrigir_rotulos(resposta, trechos)
        # Segunda barreira: o próprio LLM disse que os trechos não bastam
        motivo = "llm" if FRASE_RECUSA in resposta else None
        if motivo and pessoal and len(resposta.replace(FRASE_RECUSA, "").strip()) > 40:
            # Pergunta pessoal: a IA disse que as normas não tratam do assunto, mas
            # respondeu com os dados do SUAP; fica a resposta, sem a frase de recusa
            resposta, motivo = resposta.replace(FRASE_RECUSA, "").strip(), None
        if motivo:
            resposta = f"{FRASE_RECUSA} {ORIENTACAO_RECUSA_SUAP if pessoal else ORIENTACAO_RECUSA}"

    resultado = {
        "pergunta": original,
        "pergunta_completa": pergunta if pergunta != original else None,
        "curso": curso,
        "modo": "rag",
        "modelo": modelo_que_respondeu(),
        "resposta": resposta,
        "recusou": motivo is not None,
        "motivo_recusa": motivo,
        "fontes": [{"doc": t["documento"], "artigo": t["artigo"], "pagina": t["pagina"],
                    "citacao": t["citacao"], "similaridade": t["similaridade"],
                    "trecho": t["texto"]} for t in trechos],
        "citacoes": extrair_citacoes(resposta),
        "chunks_recuperados": [{"id": t["id"], "similaridade": t["similaridade"]}
                               for t in trechos],
        "tempo_ms": round((time.perf_counter() - inicio) * 1000),
        "usou_suap": pessoal,
    }
    if salvar_log:
        # LGPD: a resposta pode ter faltas e notas do aluno; fica fora do log
        registrar({**resultado, "resposta": "[omitida: usou dados do SUAP]",
                   "citacoes": []} if aluno else resultado)
    return resultado


def responder_sem_rag(pergunta, salvar_log=True, ao_receber=None):
    """Modo de comparação: o LLM responde sozinho, sem nenhum trecho dos documentos."""
    inicio = time.perf_counter()
    resposta = chamar_llm(PROMPT_SEM_RAG, pergunta, ao_receber)
    resultado = {
        "pergunta": pergunta,
        "modo": "sem_rag",
        "modelo": modelo_que_respondeu(),
        "resposta": resposta,
        "recusou": False,
        "motivo_recusa": None,
        "fontes": [],
        "citacoes": extrair_citacoes(resposta),
        "chunks_recuperados": [],
        "tempo_ms": round((time.perf_counter() - inicio) * 1000),
    }
    if salvar_log:
        registrar(resultado)
    return resultado


def main():
    parser = argparse.ArgumentParser(description="Responde uma pergunta sobre as normas do IFPI.")
    parser.add_argument("pergunta")
    parser.add_argument("--sem-rag", action="store_true",
                        help="responde sem consultar os documentos (modo de comparação)")
    parser.add_argument("--curso", help="curso do aluno, ex.: 'Tecnologia em Análise e "
                                        "Desenvolvimento de Sistemas (Teresina Central)'")
    parser.add_argument("--demo", choices=list(suap.PERFIS_DEMO),
                        help="responde como um aluno fictício conectado ao SUAP")
    args = parser.parse_args()

    if args.sem_rag:
        r = responder_sem_rag(args.pergunta)
    else:
        r = responder(args.pergunta, curso=args.curso,
                      aluno=suap.PERFIS_DEMO[args.demo] if args.demo else None)
    print(r["resposta"])
    print(f"\n({r['modo']}, {r['modelo']}, {r['tempo_ms']} ms"
          f"{', recusou por ' + r['motivo_recusa'] if r['recusou'] else ''})")
    if r["fontes"]:
        print("\nTrechos recuperados:")
        for f in r["fontes"]:
            print(f"  {f['similaridade']:.3f}  {f['citacao']}")


if __name__ == "__main__":
    main()
