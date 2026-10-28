"""
Integração com o SUAP: busca os dados do próprio aluno (boletim e requisitos
de conclusão) para responder perguntas sobre a situação dele, como "quantas
faltas ainda posso ter em Banco de Dados II?".

As contas (faltas restantes, nota necessária no exame final) são feitas aqui,
em Python, e não pelo modelo de linguagem, que erra aritmética. A IA só
redige a resposta com os números prontos e a regra das normas.

Privacidade (LGPD): a senha só é usada para pedir o token ao SUAP e não é
guardada; os dados do aluno ficam na memória da sessão e não vão para o log.

Sem acesso ao SUAP, o modo demonstração usa alunos fictícios (PERFIS_DEMO).

Uso:
    python src/suap.py --demo "Aluna regular"
    python src/suap.py --usuario 20231ADSTSA0001   # pede a senha
"""

import argparse
import getpass
import math
import unicodedata

import config  # primeiro: ativa o modo offline do modelo, se já baixado

import httpx

# Regras da Organização Didática (RN 253/2025) usadas nas contas. Esses artigos
# entram sempre no prompt das perguntas pessoais, para a IA citar a regra certa.
ARQUIVO_REGRAS = "rn253_2025_od.pdf"
ARTIGOS_REGRAS = ["114", "115"]
FREQUENCIA_MINIMA = 0.75   # Art. 114
MEDIA_APROVACAO = 7.0      # Art. 114
MEDIA_EXAME = 4.0          # Art. 115: abaixo disso, reprovado sem exame
MEDIA_FINAL_MINIMA = 6.0   # Art. 115, § 2º: MF = (MS + EF) / 2 >= 6


class ErroSUAP(Exception):
    """Falha ao falar com o SUAP (login recusado, fora do ar etc.)."""


def entrar(usuario, senha):
    """Pede o token ao SUAP. A senha não é guardada em lugar nenhum."""
    try:
        resposta = httpx.post(f"{config.SUAP_URL}/api/token/pair",
                              json={"username": usuario, "password": senha}, timeout=20)
    except httpx.HTTPError as erro:
        raise ErroSUAP("Não consegui falar com o SUAP. Tente de novo mais tarde.") from erro
    if resposta.status_code in (400, 401):
        raise ErroSUAP("Matrícula ou senha incorretas.")
    if resposta.status_code != 200:
        raise ErroSUAP(f"O SUAP respondeu com erro ({resposta.status_code}).")
    return resposta.json()["access"]


def _get(token, caminho):
    try:
        resposta = httpx.get(f"{config.SUAP_URL}/api/{caminho}", timeout=20,
                             headers={"Authorization": f"Bearer {token}"})
    except httpx.HTTPError as erro:
        raise ErroSUAP("Não consegui falar com o SUAP. Tente de novo mais tarde.") from erro
    if resposta.status_code == 401:
        raise ErroSUAP("A sessão do SUAP expirou. Entre de novo.")
    if resposta.status_code != 200:
        raise ErroSUAP(f"O SUAP respondeu com erro ({resposta.status_code}) em {caminho}.")
    return resposta.json()


def carregar_aluno(token):
    """
    Busca no SUAP os dados do aluno e devolve no formato usado pelo assistente:
    {"nome", "curso", "ira", "periodo": "2026.1", "disciplinas": [...],
     "requisitos": {...}}. Só o período letivo mais recente entra.
    """
    dados = _get(token, "ensino/meus-dados-aluno/")
    periodos = _get(token, "ensino/meus-periodos-letivos/")["results"]
    atual = max(periodos, key=lambda p: (p["ano_letivo"], p["periodo_letivo"]))
    boletim = _get(token, f"ensino/meu-boletim/{atual['ano_letivo']}/{atual['periodo_letivo']}/")
    try:
        requisitos = _get(token, "ensino/requisitos-conclusao/")
    except ErroSUAP:
        requisitos = {}  # nem todo curso tem esse resumo; o resto ainda funciona
    return {
        "nome": dados.get("nome") or dados.get("email_academico", ""),
        "curso": dados.get("curso", ""),
        "ira": dados.get("ira"),
        "periodo": f"{atual['ano_letivo']}.{atual['periodo_letivo']}",
        "disciplinas": [_disciplina(d) for d in boletim["results"]],
        "requisitos": _requisitos(requisitos),
    }


def _numero(valor):
    """Nota do SUAP (número, texto "7,5" ou {"nota": ...}) como float, ou None."""
    if isinstance(valor, dict):
        valor = valor.get("nota")
    if valor in (None, ""):
        return None
    try:
        return float(str(valor).replace(",", "."))
    except ValueError:
        return None


def _disciplina(d):
    return {
        "nome": d["disciplina"],
        "carga_horaria": d["carga_horaria"],
        "faltas": d["numero_faltas"],
        "frequencia": d.get("percentual_carga_horaria_frequentada"),
        "notas": [n for n in (_numero(d.get(f"nota_etapa_{i}")) for i in range(1, 5))
                  if n is not None],
        "media": _numero(d.get("media_disciplina")),
        "exame": _numero(d.get("nota_avaliacao_final")),
        "situacao": d.get("situacao", ""),
    }


def _requisitos(r):
    """
    Horas esperadas, cumpridas e pendentes por requisito (atividades
    complementares, estágio, TCC...). A API não documenta o formato interno de
    cada campo; aceitamos {"esperado", "cumprido", "pendente"} e variações.
    """
    resultado = {}
    for chave, valor in r.items():
        if not isinstance(valor, dict):
            continue
        horas = {}
        for campo, numero in valor.items():
            nome = campo.lower()
            for tipo in ("esperad", "cumprid", "pendent"):
                if nome.startswith(tipo) and _numero(numero) is not None:
                    horas[tipo] = _numero(numero)
        if horas:
            resultado[chave] = horas
    return resultado


# --- Contas ------------------------------------------------------------------

def limite_faltas(carga_horaria):
    """Faltas permitidas: 25% da carga horária (frequência mínima de 75%, Art. 114)."""
    return math.floor(carga_horaria * (1 - FREQUENCIA_MINIMA))


def nota_necessaria_exame(media_semestral):
    """Nota mínima no exame final: (MS + EF) / 2 >= 6, logo EF >= 12 - MS (Art. 115)."""
    return round(2 * MEDIA_FINAL_MINIMA - media_semestral, 1)


def analisar(disciplina):
    """Situação de uma disciplina, com as contas já feitas, em frases curtas."""
    d = disciplina
    limite = limite_faltas(d["carga_horaria"])
    restantes = limite - d["faltas"]
    linhas = [f"Carga horária: {d['carga_horaria']} h/a. Faltas: {d['faltas']}. "
              f"Limite de faltas (25% da carga horária): {limite}."]
    if restantes >= 0:
        linhas.append(f"Ainda pode ter {_faltas(restantes)} sem reprovar por falta.")
    else:
        linhas.append(f"Já passou do limite em {_faltas(-restantes)}: reprovado por falta "
                      "(frequência abaixo de 75%).")
    if d["notas"]:
        linhas.append("Notas das etapas: " + ", ".join(_br(n) for n in d["notas"]) + ".")
    ms = d["media"]
    if ms is not None:
        linhas.append(f"Média semestral: {_br(ms)}.")
        if ms >= MEDIA_APROVACAO:
            linhas.append("Pela nota, está aprovado por média (7,0 ou mais).")
        elif ms < MEDIA_EXAME:
            linhas.append("Média abaixo de 4,0: reprovado por nota, sem direito a exame final.")
        elif restantes < 0:
            linhas.append("Média entre 4,0 e 7,0, mas sem direito a exame final, que exige "
                          "pelo menos 75% de frequência.")
        else:
            ef = nota_necessaria_exame(ms)
            linhas.append(f"Média entre 4,0 e 7,0: vai para o exame final e precisa de "
                          f"pelo menos {_br(ef)} no exame para a média final chegar a 6,0.")
    if d["situacao"]:
        linhas.append(f"Situação no SUAP: {d['situacao']}.")
    return " ".join(linhas)


def _faltas(n):
    return f"{n} falta" if n == 1 else f"{n} faltas"


def _br(numero):
    return f"{numero:.1f}".replace(".", ",")


def resumo(aluno):
    """
    Bloco de texto com a situação do aluno, que entra no prompt. Os números
    já vêm calculados; a IA só precisa escolher o que responde à pergunta.
    """
    partes = [f"Curso: {aluno['curso']}. Período letivo: {aluno['periodo']}."]
    if aluno.get("ira"):
        partes.append(f"IRA: {aluno['ira']}.")
    partes.append("Disciplinas do período:")
    for d in aluno["disciplinas"]:
        partes.append(f"- {d['nome']}: {analisar(d)}")
    if aluno["requisitos"]:
        partes.append("Requisitos para concluir o curso (horas):")
    nomes = {"atividades_complementares": "Atividades complementares",
             "pratica_profissional_estagio": "Estágio", "tcc": "TCC",
             "regulares_obrigatorios": "Disciplinas obrigatórias"}
    for chave, horas in aluno["requisitos"].items():
        if chave in nomes:
            partes.append(f"- {nomes[chave]}: esperado {horas.get('esperad', '?')} h, "
                          f"cumprido {horas.get('cumprid', '?')} h, "
                          f"pendente {horas.get('pendent', '?')} h.")
    return "\n".join(partes)


def _sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                   if unicodedata.category(c) != "Mn")


PALAVRAS_PESSOAIS = ["falta", "nota", "media", "exame", "frequencia", "ira", "reprov",
                     "aprov", "minha", "meu ", "meus", "minhas", "horas complementares"]


def pergunta_pessoal(pergunta, aluno):
    """
    A pergunta é sobre a situação do aluno? (cita uma disciplina dele ou fala
    de faltas, notas etc.). Nesse caso a resposta pode vir dos dados do SUAP,
    mesmo que a busca nas normas não ache nada muito parecido.
    """
    texto = _sem_acento(pergunta)
    if any(p in texto for p in PALAVRAS_PESSOAIS):
        return True
    return any(_sem_acento(d["nome"]) in texto for d in aluno["disciplinas"])


# --- Modo demonstração -------------------------------------------------------

def _d(nome, ch, faltas, notas, situacao="Cursando"):
    media = round(sum(notas) / len(notas), 1) if len(notas) == 2 else None
    return {"nome": nome, "carga_horaria": ch, "faltas": faltas,
            "frequencia": round(100 * (1 - faltas / ch), 1), "notas": notas,
            "media": media, "exame": None, "situacao": situacao}


ADS = "Tecnologia em Análise e Desenvolvimento de Sistemas"

# Alunos fictícios, para a demonstração e para eval/avaliar_suap.py
PERFIS_DEMO = {
    "Aluna regular": {
        "nome": "Aluna regular (fictícia)", "curso": ADS, "ira": "8,1", "periodo": "2026.1",
        "disciplinas": [
            _d("Banco de Dados II", 60, 8, [7.5, 8.0]),
            _d("Engenharia de Software I", 80, 4, [9.0]),
            _d("Programação Orientada a Objetos", 80, 10, [6.0, 7.0]),
            _d("Redes de Computadores", 60, 2, [8.5, 9.5]),
        ],
        "requisitos": {"atividades_complementares": {"esperad": 100, "cumprid": 64,
                                                     "pendent": 36}},
    },
    "Aluno em risco": {
        "nome": "Aluno em risco (fictício)", "curso": ADS, "ira": "5,2", "periodo": "2026.1",
        "disciplinas": [
            _d("Estrutura de Dados", 80, 21, [3.0, 4.0]),
            _d("Banco de Dados I", 60, 14, [5.0, 6.0]),
            _d("Sistemas Operacionais", 60, 16, [2.0, 3.0]),
            _d("Programação Web I", 80, 6, [7.0, 7.5]),
        ],
        "requisitos": {"atividades_complementares": {"esperad": 100, "cumprid": 20,
                                                     "pendent": 80}},
    },
}


def main():
    parser = argparse.ArgumentParser(description="Mostra a situação do aluno vinda do SUAP.")
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--usuario", help="matrícula no SUAP (a senha é pedida)")
    grupo.add_argument("--demo", choices=list(PERFIS_DEMO), help="aluno fictício")
    args = parser.parse_args()
    if args.demo:
        aluno = PERFIS_DEMO[args.demo]
    else:
        aluno = carregar_aluno(entrar(args.usuario, getpass.getpass("Senha do SUAP: ")))
    print(resumo(aluno))


if __name__ == "__main__":
    main()
