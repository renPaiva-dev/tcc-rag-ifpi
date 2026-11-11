"""
Chamada ao modelo de linguagem: local (Ollama, padrão) ou por uma API no
padrão OpenAI (Groq, Gemini, OpenRouter...), conforme LLM_PROVEDOR (config.py).
Usado para escrever as respostas (answer.py) e para reescrever a pergunta
antes da busca (retrieve.py).
"""

import json
import re
import time
from functools import lru_cache

import config  # primeiro: ativa o modo offline do modelo, se já baixado

import httpx
import ollama


def chamar_llm(prompt_sistema, mensagem, ao_receber=None, modelo=None):
    """
    Envia o prompt ao modelo e devolve o texto da resposta. O modelo pode ser
    local (Ollama, padrão) ou de uma API no padrão OpenAI (Groq, OpenRouter,
    Gemini...), conforme LLM_PROVEDOR (ver config.py).

    Se `ao_receber` for passado, a função é chamada com o texto parcial a cada
    pedaço (streaming), para a interface ir mostrando. `modelo` troca o modelo
    padrão (config.MODELO_LLM) nesta chamada.
    """
    mensagens = [{"role": "system", "content": prompt_sistema},
                 {"role": "user", "content": mensagem}]
    modelo = modelo or config.MODELO_LLM
    if config.LLM_PROVEDOR == "api":
        texto = _chamar_api_com_reserva(mensagens, ao_receber, modelo)
    else:
        texto = _chamar_ollama(mensagens, ao_receber, modelo)
    # Garantia extra: remove um eventual raciocínio até o </think> (o <think> de
    # abertura às vezes vem do próprio template do modelo e não aparece no texto)
    texto = re.sub(r"^.*?</think>", "", texto, flags=re.DOTALL).strip()
    # Alguns modelos por API escrevem a citação com colchetes de largura total
    # (【Documento, Art. 54】) ou com espaços especiais ("Art.\u202f54"), e o
    # sistema deixava de reconhecer a fonte
    return texto.translate(CARACTERES_ESPECIAIS)


CARACTERES_ESPECIAIS = str.maketrans({"【": "[", "】": "]", "\u00a0": " ", "\u202f": " ",
                                      "\u2009": " ", "\u2011": "-"})


def _chamar_ollama(mensagens, ao_receber, modelo):
    try:
        partes = ollama.chat(
            model=modelo,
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


def _chamar_api_com_reserva(mensagens, ao_receber, modelo):
    """
    Se a cota diária do modelo acabou, tenta os de reserva (config.MODELOS_RESERVA),
    que têm cotas próprias. O modelo que respondeu fica em ultimo_modelo, para o log.
    """
    global ultimo_modelo
    candidatos = [modelo] + [m for m in config.MODELOS_RESERVA if m != modelo]
    for i, candidato in enumerate(candidatos):
        try:
            texto = _chamar_api(mensagens, ao_receber, candidato)
            ultimo_modelo = candidato
            return texto
        except CotaEsgotada:
            if i == len(candidatos) - 1:
                raise ErroLLM("O limite diário de uso da IA acabou. "
                              "Tente de novo mais tarde.") from None


ultimo_modelo = None


class CotaEsgotada(Exception):
    """A cota diária deste modelo acabou; outro modelo pode ter cota."""


def _chamar_api(mensagens, ao_receber, modelo, tentativas=3):
    """
    API no padrão OpenAI (/chat/completions), com streaming por eventos (SSE).
    Se o serviço estiver sobrecarregado (503) ou demorar demais, tenta de novo.
    """
    for tentativa in range(tentativas):
        try:
            return _chamar_api_uma_vez(mensagens, ao_receber, modelo)
        except (ServicoOcupado, httpx.TimeoutException) as erro:
            if tentativa == tentativas - 1:
                raise ErroLLM("O serviço de IA está sobrecarregado agora. "
                              "Tente de novo em alguns minutos.") from None
            espera = getattr(erro, "espera", None) or 5 * (tentativa + 1)
            time.sleep(min(espera, 60))


class ServicoOcupado(Exception):
    """
    O serviço de IA está cheio (5xx) ou no limite por minuto (429): vale
    esperar `espera` segundos (o que o serviço indicar) e tentar de novo.
    """
    def __init__(self, espera=None):
        super().__init__()
        self.espera = espera


def _chamar_api_uma_vez(mensagens, ao_receber, modelo):
    corpo = {"model": modelo, "messages": mensagens,
             "temperature": 0, "stream": True}
    cabecalho = {"Authorization": f"Bearer {config.LLM_API_KEY}"}
    texto = ""
    with httpx.stream("POST", f"{config.LLM_API_URL}/chat/completions", json=corpo,
                      headers=cabecalho, timeout=60) as resposta:
        if resposta.status_code == 429:
            # Limite por minuto: o serviço diz quanto esperar. Mais de um minuto é
            # o limite diário, e aí não adianta tentar de novo agora
            espera = float(resposta.headers.get("retry-after") or 20)
            if espera > 60:
                # Na Groq grátis: 200 mil tokens por dia por modelo, em janela de 24 h
                raise CotaEsgotada()
            raise ServicoOcupado(espera)
        if resposta.status_code >= 500:
            raise ServicoOcupado()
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


PROMPT_REESCRITA = """Você ajuda a buscar trechos nas normas acadêmicas do IFPI (Instituto \
Federal do Piauí): Organização Didática, regulamentos de TCC, estágio, atividades complementares, \
quebra de pré-requisito, disciplinas eletivas, assistência estudantil, calendário acadêmico e \
projetos pedagógicos de curso (PPC).

Reescreva a pergunta do aluno como ela apareceria numa norma acadêmica brasileira, trocando as \
palavras do dia a dia pelos termos técnicos que essas normas usam para o assunto. Não responda à \
pergunta e não invente regras. Escreva só a pergunta reescrita, em uma linha."""

PROMPT_HYDE = """Você conhece as normas acadêmicas de institutos federais brasileiros (organização \
didática, regulamentos de TCC, estágio, atividades complementares, quebra de pré-requisito, \
assistência estudantil, calendário acadêmico, projetos pedagógicos de curso).

Escreva o artigo de norma (2 a 4 frases, no estilo de um regulamento, com os termos técnicos \
que essas normas usam) que provavelmente responde à pergunta do aluno. Não precisa acertar \
números ou prazos: o texto só serve para encontrar o artigo verdadeiro. Escreva só o artigo."""


PROMPT_SEGUIMENTO = """Você recebe o começo de uma conversa entre um aluno e o assistente \
acadêmico do IFPI e a nova mensagem do aluno. A nova mensagem pode depender da conversa \
("e em Banco de Dados?", "e se eu já tiver concluído?", "qual o prazo disso?").

Reescreva a nova mensagem como uma pergunta completa, que se entenda sozinha, trazendo da \
conversa o que ela deixou subentendido (disciplina, assunto, documento). Mantenha a pergunta \
na voz do aluno ("eu", "minha"). Escreva as disciplinas pelo nome completo (por exemplo, "POO" \
-> "Programação Orientada a Objetos"), usando a lista de disciplinas do aluno, se houver. Se a \
mensagem já se entende sozinha, devolva-a igual. Não responda à pergunta e não acrescente \
fontes, artigos ou documentos. Escreva só a pergunta, em uma linha."""


def pergunta_completa(pergunta, anteriores, disciplinas=()):
    """
    Memória de conversa: transforma uma pergunta de seguimento ("e em BD II?")
    numa pergunta que se entende sozinha ("quantas faltas ainda posso ter em
    Banco de Dados II?"), usando as últimas trocas (`anteriores`: [(pergunta,
    resposta)]) e, se houver, as `disciplinas` do aluno no SUAP (para trocar
    siglas pelo nome). A busca e os dados do SUAP usam essa versão. Sem conversa
    anterior, ou se a IA falhar, devolve a pergunta como veio.
    """
    if not anteriores:
        return pergunta
    conversa = "\n".join(f"Aluno: {p}\nAssistente: {r[:500]}" for p, r in anteriores)
    if disciplinas:
        conversa = f"Disciplinas do aluno: {'; '.join(disciplinas)}\n\n{conversa}"
    try:
        completa = chamar_llm(PROMPT_SEGUIMENTO,
                              f"Conversa:\n{conversa}\n\nNova mensagem do aluno: {pergunta}",
                              modelo=config.MODELO_EXPANSAO)
    except ErroLLM:
        return pergunta
    completa = completa.strip().split("\n")[0].strip().strip('"')
    return completa or pergunta


@lru_cache(maxsize=256)
def expandir_pergunta(pergunta):
    """
    Duas versões da pergunta para a busca:
      - a pergunta reescrita com os termos técnicos das normas;
      - um artigo de norma imaginário que a responderia (técnica HyDE).
    O aluno escreve "largar a matéria"; a norma, "cancelamento de disciplina".
    Devolve (reescrita, artigo); se algo falhar, ("", "") e a busca segue só
    com a pergunta original.
    """
    try:
        modelo = config.MODELO_EXPANSAO
        reescrita = chamar_llm(PROMPT_REESCRITA, pergunta, modelo=modelo).strip().split("\n")[0]
        artigo = chamar_llm(PROMPT_HYDE, pergunta, modelo=modelo).strip()
    except ErroLLM:
        return "", ""
    return reescrita, artigo
