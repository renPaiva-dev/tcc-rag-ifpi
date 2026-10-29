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

import httpx
import ollama

import suap
from retrieve import buscar, trechos_dos_artigos

# Frase fixa de recusa. Ser sempre a mesma permite contar, na avaliação,
# quantas vezes o sistema se recusou a responder.
FRASE_RECUSA = "Não encontrei essa informação nos documentos oficiais que consultei."
ORIENTACAO_RECUSA = ("Procure a Coordenação do seu curso ou a CORES do campus "
                     "para confirmar.")

PROMPT_RAG = f"""Você é o assistente acadêmico do IFPI (Instituto Federal do Piauí) e responde \
dúvidas de alunos de graduação (cursos superiores) sobre as normas da instituição.

Regras:
1. Responda SOMENTE com base nos trechos de documentos fornecidos. Não use conhecimento próprio.
2. Se os trechos não bastarem para responder, diga exatamente: "{FRASE_RECUSA}" e nada mais.
3. Depois de cada afirmação, cite a fonte copiando o rótulo entre colchetes que aparece antes \
do trecho, por exemplo [Organização Didática (RN 253/2025), Art. 54, p. 17].
4. Nunca invente prazos, valores, percentuais ou números de artigo.
5. Use linguagem simples e direta, falando com o aluno ("você"). Seja breve: no máximo 150 palavras."""

# Com o aluno conectado ao SUAP, a mensagem traz também a situação dele
PROMPT_RAG_ALUNO = PROMPT_RAG.replace(
    "1. Responda SOMENTE com base nos trechos de documentos fornecidos.",
    "1. Responda SOMENTE com base nos trechos de documentos fornecidos e na situação do "
    "aluno.") + """
6. A "Situação do aluno" vem do boletim dele no SUAP, com as contas já feitas pelo \
sistema. Se a pergunta for sobre a situação dele, use esses números exatamente como \
estão (não refaça contas), diga que vêm do boletim no SUAP e, se algum trecho trouxer \
a regra que se aplica, cite-o com o rótulo.
7. Nunca afirme datas, previsões ou conclusões sobre a situação do aluno que não estejam \
escritas na "Situação do aluno". Se a pergunta pedir algo que não está lá, diga o que os \
dados mostram e que o sistema não consegue calcular o resto."""

PROMPT_SEM_RAG = """Você é o assistente acadêmico do IFPI (Instituto Federal do Piauí) e responde \
dúvidas de alunos sobre as normas da instituição.

Regras:
1. Quando possível, cite a norma (documento e artigo) em que a resposta se baseia, entre colchetes.
2. Se não souber a resposta, diga que não sabe.
3. Use linguagem simples e direta, falando com o aluno ("você"). Seja breve: no máximo 150 palavras."""


def chamar_llm(prompt_sistema, mensagem, ao_receber=None):
    """
    Envia o prompt ao modelo e devolve o texto da resposta. O modelo pode ser
    local (Ollama, padrão) ou de uma API no padrão OpenAI (Groq, OpenRouter,
    Gemini...), conforme LLM_PROVEDOR (ver config.py).

    Se `ao_receber` for passado, a função é chamada com o texto parcial a cada
    pedaço (streaming), para a interface ir mostrando.
    """
    mensagens = [{"role": "system", "content": prompt_sistema},
                 {"role": "user", "content": mensagem}]
    if config.LLM_PROVEDOR == "api":
        texto = _chamar_api(mensagens, ao_receber)
    else:
        texto = _chamar_ollama(mensagens, ao_receber)
    # Garantia extra: remove um eventual raciocínio até o </think> (o <think> de
    # abertura às vezes vem do próprio template do modelo e não aparece no texto)
    return re.sub(r"^.*?</think>", "", texto, flags=re.DOTALL).strip()


def _chamar_ollama(mensagens, ao_receber):
    try:
        partes = ollama.chat(
            model=config.MODELO_LLM,
            messages=mensagens,
            think=False,  # o Qwen3 pode "pensar em voz alta"; aqui não precisamos disso
            options={
                "temperature": 0,   # respostas determinísticas: importante para a avaliação
                "num_ctx": 8192,    # espaço para o prompt + até 6 trechos
            },
            stream=True,
        )
        texto = ""
        for parte in partes:
            texto += parte.message.content
            if ao_receber:
                ao_receber(texto)
    except ConnectionError as erro:
        raise SystemExit("Não consegui falar com o Ollama. Ele está instalado e rodando? "
                         "Teste com: ollama list") from erro
    return texto


def _chamar_api(mensagens, ao_receber):
    """API no padrão OpenAI (/chat/completions), com streaming por eventos (SSE)."""
    corpo = {"model": config.MODELO_LLM, "messages": mensagens,
             "temperature": 0, "stream": True}
    cabecalho = {"Authorization": f"Bearer {config.LLM_API_KEY}"}
    texto = ""
    with httpx.stream("POST", f"{config.LLM_API_URL}/chat/completions", json=corpo,
                      headers=cabecalho, timeout=60) as resposta:
        if resposta.status_code == 429:
            raise ErroLLM("Muitas perguntas ao mesmo tempo. Espere um minuto e tente de novo.")
        if resposta.status_code != 200:
            raise ErroLLM(f"O serviço de IA respondeu com erro ({resposta.status_code}).")
        for linha in resposta.iter_lines():
            if not linha.startswith("data: ") or linha == "data: [DONE]":
                continue
            escolhas = json.loads(linha[6:]).get("choices") or [{}]
            texto += escolhas[0].get("delta", {}).get("content") or ""
            if ao_receber:
                ao_receber(texto)
    return texto


class ErroLLM(Exception):
    """Falha do serviço de IA (limite de uso, fora do ar), com mensagem para o aluno."""


def extrair_citacoes(resposta):
    """Lista os rótulos [..] citados na resposta (usado na avaliação)."""
    return list(dict.fromkeys(re.findall(r"\[([^\[\]]+)\]", resposta)))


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
    return resposta


def registrar(resultado):
    """Acrescenta a interação em logs/interacoes.jsonl (uma linha JSON por interação)."""
    config.ARQUIVO_LOG.parent.mkdir(parents=True, exist_ok=True)
    registro = {"timestamp": datetime.now().isoformat(timespec="seconds"), **resultado}
    with open(config.ARQUIVO_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")


def responder(pergunta, salvar_log=True, ao_receber=None, curso=None, aluno=None):
    """
    Modo RAG: busca os trechos e responde com base neles. `ao_receber`: ver chamar_llm.
    `curso` ('Curso (Campus)'): inclui o PPC desse curso na busca (ver buscar).
    `aluno` (de suap.carregar_aluno ou suap.PERFIS_DEMO): inclui a situação do
    aluno, para perguntas como "quantas faltas ainda posso ter em BD II?".

    Retorna um dicionário com: pergunta, curso, modo, modelo, resposta, recusou,
    motivo_recusa, fontes, citacoes, chunks_recuperados e tempo_ms.
    """
    inicio = time.perf_counter()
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
        situacao = f"Situação do aluno:\n{suap.resumo(aluno, pergunta)}\n\n" if aluno else ""
        mensagem = (f"Trechos dos documentos:\n\n{contexto}\n\n{situacao}"
                    f"Data de hoje: {datetime.now():%d/%m/%Y} (para saber o que já passou "
                    f"e o que ainda vem)\n"
                    f"Curso do aluno: {curso or 'não informado'}\n"
                    f"Pergunta do aluno: {pergunta}")
        resposta = chamar_llm(PROMPT_RAG_ALUNO if aluno else PROMPT_RAG, mensagem, ao_receber)
        if aluno:
            resposta = corrigir_rotulos(resposta, trechos)
        # Segunda barreira: o próprio LLM disse que os trechos não bastam
        motivo = "llm" if FRASE_RECUSA in resposta else None
        if motivo:
            resposta = f"{FRASE_RECUSA} {ORIENTACAO_RECUSA}"

    resultado = {
        "pergunta": pergunta,
        "curso": curso,
        "modo": "rag",
        "modelo": config.MODELO_LLM,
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
        "usou_suap": aluno is not None,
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
        "modelo": config.MODELO_LLM,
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
