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
    python src/suap.py --usuario 20231ADSTSA0001 --diagnostico   # sem mostrar dados
"""

import argparse
import csv
import datetime
import getpass
import math
import re
import unicodedata

import config  # primeiro: ativa o modo offline do modelo, se já baixado

import httpx

# Regras da Organização Didática (RN 253/2025) usadas nas contas. Esses artigos
# entram sempre no prompt das perguntas pessoais, para a IA citar a regra certa.
REGRAS = [("rn253_2025_od.pdf", ["114", "115"])]
# Nas perguntas sobre formatura, entra também a quebra de pré-requisito
# (RN 192/2023), que aparece na previsão de conclusão
REGRAS_CONCLUSAO = [("rn192_2023_prereq.pdf", ["2", "6"])]
PALAVRAS_CONCLUSAO = ["formar", "formo", "formatura", "conclu", "termin", "acabar o curso"]


def regras_da_pergunta(pergunta):
    """Artigos das normas que entram sempre no contexto de uma pergunta pessoal."""
    texto = _sem_acento(pergunta)
    if any(p in texto for p in PALAVRAS_CONCLUSAO):
        return REGRAS + REGRAS_CONCLUSAO
    return REGRAS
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
    {"nome", "curso", "ira", "periodo": "2026.2", "disciplinas": [...],
     "requisitos": {...}}. Só o período letivo atual entra.
    """
    dados = _get(token, "ensino/meus-dados-aluno/")
    periodos = _get(token, "ensino/meus-periodos-letivos/")["results"]
    atual = max(periodos, key=lambda p: (p["ano_letivo"], p["periodo_letivo"]))
    disciplinas = _disciplinas_do_periodo(token, atual["ano_letivo"], atual["periodo_letivo"])
    # Histórico dos períodos anteriores: o que já foi aprovado (para a previsão)
    historico = []
    for p in periodos:
        if p == atual:
            continue
        try:
            anteriores = _disciplinas_do_periodo(token, p["ano_letivo"], p["periodo_letivo"])
        except ErroSUAP:
            continue
        historico += [{**d, "periodo": f"{p['ano_letivo']}.{p['periodo_letivo']}"}
                      for d in anteriores]
    try:
        requisitos = _get(token, "ensino/requisitos-conclusao/")
    except ErroSUAP:
        requisitos = {}  # nem todo curso tem esse resumo; o resto ainda funciona
    try:
        avaliacoes = [_avaliacao(a) for a in
                      _get(token, "ensino/minhas-proximas-avaliacoes/").get("results", [])]
    except ErroSUAP:
        avaliacoes = None  # None: o SUAP não respondeu; []: nenhuma cadastrada
    turmas = _turmas(token, atual["ano_letivo"], atual["periodo_letivo"])
    return {
        "nome": dados.get("nome") or dados.get("email_academico", ""),
        "curso": dados.get("curso", ""),
        "matriz": dados.get("matriz", ""),
        "ingresso": dados.get("ingresso", ""),
        "qtd_periodos": dados.get("qtd_periodos"),
        "ira": dados.get("ira"),
        "periodo": f"{atual['ano_letivo']}.{atual['periodo_letivo']}",
        "disciplinas": disciplinas,
        "historico": historico,
        "requisitos": _requisitos(requisitos),
        "avaliacoes": avaliacoes,
        "turmas": turmas,
    }


def _turmas(token, ano, periodo):
    """
    Turmas (diários) do período: horário, sala, professores, últimas aulas e
    materiais. A API não documenta o formato de professores, aulas e materiais,
    então os campos são lidos com tolerância. None se o SUAP não responder.
    """
    try:
        lista = _get(token, f"ensino/minhas-turmas-virtuais/{ano}/{periodo}/").get("results", [])
    except ErroSUAP:
        return None
    turmas = []
    for t in lista:
        turma = {"disciplina": t.get("descricao") or t.get("sigla") or "",
                 "horario": t.get("horarios_de_aula") or "",
                 "locais": [str(x) for x in t.get("locais_de_aula") or []],
                 "professores": [], "aulas": [], "materiais": [], "trabalhos": None}
        try:
            d = _get(token, f"ensino/minha-turma-virtual/{t['id']}/")
            turma["professores"] = [_texto(p, "nome_usual", "nome") for p in d.get("professores") or []]
            turma["aulas"] = [{"data": _data(_texto(a, "data")),
                               "conteudo": _texto(a, "conteudo", "descricao")}
                              for a in d.get("aulas") or []]
            turma["materiais"] = [{"data": _data(_texto(m, "data", "data_vinculacao")),
                                   "descricao": _texto(m, "descricao", "titulo", "nome")}
                                  for m in d.get("materiais_de_aula") or []]
        except (ErroSUAP, KeyError):
            pass  # sem os detalhes, o horário e a sala ainda servem
        try:
            # Trabalhos que o professor pediu na turma virtual (com prazo de entrega);
            # não aparecem em minhas-proximas-avaliacoes
            turma["trabalhos"] = [_trabalho(x) for x in
                                  _get(token, f"ensino/diarios/{t['id']}/trabalhos/").get("results", [])]
        except (ErroSUAP, KeyError):
            pass  # None: o SUAP não devolveu os trabalhos desta turma
        turmas.append(turma)
    return turmas


def _trabalho(x):
    """Trabalho da turma virtual (TrabalhoSchema da API): título, prazo e se já expirou."""
    return {"titulo": x.get("titulo") or "", "prazo": _data(x.get("data_limite") or ""),
            "expirado": bool(x.get("expirado")), "etapa": str(x.get("etapa") or "")}


def _texto(objeto, *chaves):
    """Primeiro campo de texto presente entre `chaves` (ou o próprio valor, se for texto)."""
    if not isinstance(objeto, dict):
        return str(objeto or "")
    for chave in chaves:
        if objeto.get(chave):
            return str(objeto[chave])
    return ""


def _data(texto):
    """'2026-10-30' (ou com hora) -> '30/10/2026'; outro formato fica como está."""
    achou = re.match(r"(\d{4})-(\d{2})-(\d{2})", texto or "")
    return f"{achou[3]}/{achou[2]}/{achou[1]}" if achou else texto or ""


DIAS_SUAP = {"1": "domingo", "2": "segunda-feira", "3": "terça-feira", "4": "quarta-feira",
             "5": "quinta-feira", "6": "sexta-feira", "7": "sábado"}
TURNOS_SUAP = {"M": "manhã", "V": "tarde", "N": "noite"}


def horario_por_extenso(codigo):
    """
    O SUAP escreve o horário em código: "2N12 / 4N34" = segunda à noite, 1º e 2º
    horários; quarta à noite, 3º e 4º. Os horários de relógio de cada aula
    dependem do campus e não vêm na API. Sem o padrão, devolve o código.
    """
    partes = re.findall(r"([1-7])([MVN])(\d+)", codigo or "")
    if not partes:
        return codigo or ""
    return "; ".join(f"{DIAS_SUAP[dia]}, {TURNOS_SUAP[turno]}, "
                     f"{', '.join(n + 'º' for n in aulas)} horário" + ("s" if len(aulas) > 1 else "")
                     for dia, turno, aulas in partes) + f" (código no SUAP: {codigo})"


def _avaliacao(a):
    """Próxima avaliação cadastrada pelo professor no diário (data em dd/mm/aaaa)."""
    data = a.get("data") or ""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", data):
        data = "/".join(reversed(data.split("-")))
    return {"disciplina": a.get("diario") or "", "tipo": a.get("tipo") or a.get("sigla") or "",
            "descricao": a.get("descricao") or "", "data": data, "etapa": a.get("etapa") or ""}


def _disciplinas_do_periodo(token, ano, periodo):
    """
    Faltas e notas das disciplinas do período. O endpoint "disciplinas/{semestre}"
    traz tudo; o formato do semestre não é documentado, então testamos os dois.
    O "meu-boletim", que traz o mesmo, deu erro 500 em todos os períodos nos
    testes com o SUAP do IFPI; fica como alternativa.
    """
    for semestre in (f"{ano}.{periodo}", f"{ano}{periodo}"):
        try:
            resultado = _get(token, f"ensino/disciplinas/{semestre}/")["results"]
        except ErroSUAP as erro:
            if "expirou" in str(erro):
                raise
            continue
        if resultado:
            return [_disciplina_semestre(d) for d in resultado]
    try:
        return [_disciplina(d) for d in _get(token, f"ensino/meu-boletim/{ano}/{periodo}/")["results"]]
    except ErroSUAP:
        raise ErroSUAP(f"O SUAP não devolveu as suas disciplinas de {ano}.{periodo}. "
                       "Tente de novo mais tarde.") from None


def _numero(valor):
    """Nota do SUAP (número, texto "7,5" ou {"nota": ...}) como float, ou None."""
    if isinstance(valor, dict):
        valor = next((valor[k] for k in ("nota", "valor", "media") if k in valor), None)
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


def _media_por_tipo(medias, *trechos):
    """Nota da lista de médias ({"tipo", "nota"}) cujo tipo contém um dos trechos."""
    for m in medias:
        tipo = _sem_acento(m.get("tipo") or "")
        if any(t in tipo for t in trechos):
            return _numero(m)
    return None


def _disciplina_semestre(d):
    """
    Disciplina no formato do endpoint "disciplinas/{semestre}". As médias vêm
    numa lista com o tipo de cada uma (média da disciplina, exame final, média
    final); a média semestral é a da disciplina.
    """
    notas = [_numero(n) for n in d.get("notas") or []]
    medias = d.get("medias") or []
    situacao = d.get("situacao") or ""
    return {
        "nome": d["descricao"] or d.get("sigla", ""),
        "carga_horaria": d["ch_total_aula"],
        "carga_horaria_relogio": d.get("ch_total_relogio"),
        "faltas": d["qtd_faltas"],
        "frequencia": d.get("frequencia"),
        "notas": [n for n in notas if n is not None],
        "media": _media_por_tipo(medias, "disciplina", "md", "semestral"),
        "exame": _media_por_tipo(medias, "exame", "avaliacao final", "naf"),
        "situacao": situacao.get("rotulo", "") if isinstance(situacao, dict) else situacao,
    }


def _requisitos(r):
    """
    Horas esperadas, cumpridas e pendentes por requisito (atividades
    complementares, estágio, TCC...), no formato {"ch_esperada", "ch_cumprida",
    "ch_pendente"} devolvido pelo SUAP do IFPI.
    """
    resultado = {}
    for chave, valor in r.items():
        if not isinstance(valor, dict):
            continue
        horas = {}
        for campo, numero in valor.items():
            nome = campo.lower().removeprefix("ch_")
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
    else:
        # Sem média ainda (notas do período não lançadas): sem isso a IA não tem
        # o que dizer e recusa perguntas como "quanto preciso no exame final?"
        linhas.append("Média semestral ainda não lançada no SUAP, então ainda não dá para "
                      "saber se vai para o exame final nem calcular a nota necessária. "
                      "Regra: com média semestral de 7,0 ou mais, aprovado direto; entre "
                      "4,0 e 7,0 (e frequência de pelo menos 75%), faz o exame final e "
                      "precisa de 12 menos a média semestral; abaixo de 4,0, reprovado.")
    if d["situacao"]:
        linhas.append(f"Situação no SUAP: {d['situacao']}.")
    return " ".join(linhas)


def _faltas(n):
    return f"{n} falta" if n == 1 else f"{n} faltas"


def _br(numero):
    return f"{numero:.1f}".replace(".", ",")


def carregar_matrizes():
    """Matrizes curriculares em data/matrizes (transcritas do PPC de cada curso)."""
    matrizes = {}
    for arquivo in sorted(config.PASTA_MATRIZES.glob("*.csv")):
        with open(arquivo, encoding="utf-8") as f:
            matrizes[arquivo.stem] = [{**d, "modulo": int(d["modulo"]), "ch": int(d["ch"]),
                                       "prerequisitos": d["prerequisitos"].split()}
                                      for d in csv.DictReader(f)]
    return matrizes


def _codigo(disciplina_suap, matriz):
    """Código da disciplina do SUAP na matriz, comparando os nomes sem acento."""
    nome = _sem_acento(disciplina_suap["nome"])
    # Nome inteiro ("Banco de Dados I" não pode casar com "Banco de Dados II");
    # entre os que casam, o mais longo
    iguais = [d for d in matriz
              if re.search(r"(?<!\w)" + re.escape(_sem_acento(d["disciplina"])) + r"(?!\w)", nome)]
    return max(iguais, key=lambda d: len(d["disciplina"]))["codigo"] if iguais else None


def _aprovado(situacao):
    s = _sem_acento(situacao)
    return any(p in s for p in ("aprovad", "dispensad", "aproveitament", "certificad"))


def _proximo(ano, periodo):
    return (ano + 1, 1) if periodo == 2 else (ano, 2)


def _aceita_quebra(disciplina):
    """Sem quebra para TCC e componentes extensionistas (RN 192/2023, Art. 6º)."""
    nome = _sem_acento(disciplina["disciplina"])
    return "conclusao de curso" not in nome and "extens" not in nome


def _simular(pendentes, feitas, periodo_atual, oferta_anual, impares_no_1o, quebras=0):
    """
    Plano semestre a semestre: em cada semestre entram as disciplinas pendentes
    ofertadas nele e com os pré-requisitos cumpridos. Com `quebras`, até esse
    número de disciplinas pode ser cursado junto com o seu pré-requisito
    (quebra de pré-requisito). Devolve [(semestre, [disciplinas])], ou None se
    alguma nunca puder ser cursada.
    """
    feitas, pendentes = set(feitas), list(pendentes)
    ano, periodo = map(int, periodo_atual.split("."))
    plano = []
    while pendentes and len(plano) < 12:
        ano, periodo = _proximo(ano, periodo)
        impar = (periodo == 1) == impares_no_1o
        ofertadas = [d for d in pendentes
                     if not oferta_anual or (d["modulo"] % 2 == 1) == impar]
        agora = [d for d in ofertadas if all(r in feitas for r in d["prerequisitos"])]
        no_semestre = feitas | {d["codigo"] for d in agora}
        for d in ofertadas:
            if (quebras and d not in agora and _aceita_quebra(d)
                    and all(r in no_semestre for r in d["prerequisitos"])):
                agora.append(d)
                quebras -= 1
        plano.append((f"{ano}.{periodo}", agora))
        feitas |= {d["codigo"] for d in agora}
        pendentes = [d for d in pendentes if d not in agora]
    return None if pendentes else plano


def _descrever(plano):
    return "; ".join(f"{sem}: " + (", ".join(d["disciplina"] for d in ds) or "nada a cursar")
                     for sem, ds in plano)


def previsao_conclusao(aluno):
    """
    Quando as disciplinas obrigatórias acabam, simulando semestre a semestre:
      - já cumpridas: as aprovadas no histórico; as do período atual contam
        como aprovadas no fim dele;
      - só entra no semestre a disciplina com todos os pré-requisitos cumpridos;
      - supõe aprovação em tudo daí em diante e nenhum choque de horário.
    A oferta é o que o sistema não sabe. Por isso há dois cenários:
      - melhor caso: toda disciplina é ofertada em todo semestre;
      - pior caso: cada disciplina só é ofertada uma vez por ano, no semestre
        do seu módulo (entrada anual: PPC, 40 vagas por ano).
    Usa a matriz cujos nomes mais batem com o histórico do aluno. Sem matriz
    ou sem histórico, devolve None e a IA diz que não consegue calcular.
    """
    cursadas = aluno.get("historico", []) + aluno["disciplinas"]
    melhor, acertos = None, 0
    for matriz in carregar_matrizes().values():
        n = sum(_codigo(d, matriz) is not None for d in cursadas)
        if n > acertos:
            melhor, acertos = matriz, n
    if not melhor or acertos < len(cursadas) / 2:
        return None
    por_codigo = {d["codigo"]: d for d in melhor}

    feitas = {_codigo(d, melhor) for d in aluno.get("historico", []) if _aprovado(d["situacao"])}
    feitas |= {_codigo(d, melhor) for d in aluno["disciplinas"]}  # supõe aprovação no período
    feitas.discard(None)
    pendentes = [d for d in melhor if d["codigo"] not in feitas]
    if not pendentes:
        return (f"Se for aprovado em todas as disciplinas de {aluno['periodo']}, conclui as "
                f"disciplinas obrigatórias neste período.")

    impares_no_1o = not str(aluno.get("ingresso") or "").rstrip().endswith("2")
    rapido = _simular(pendentes, feitas, aluno["periodo"], False, impares_no_1o)
    lento = _simular(pendentes, feitas, aluno["periodo"], True, impares_no_1o)
    if not rapido or not lento:
        return None
    # Até 2 quebras de pré-requisito por curso (RN 192/2023, Art. 6º); o sistema
    # não sabe se o aluno já usou alguma
    com_quebra = _simular(pendentes, feitas, aluno["periodo"], False, impares_no_1o, quebras=2)

    # O que segura a conclusão: pendentes que dependem de outra pendente
    codigos = {d["codigo"] for d in pendentes}
    cadeias = [f"{d['disciplina']} exige "
               + ", ".join(por_codigo[r]["disciplina"] for r in d["prerequisitos"] if r in codigos)
               for d in pendentes if any(r in codigos for r in d["prerequisitos"])]

    texto = (f"Simulação do sistema, supondo aprovação em todas as disciplinas de "
             f"{aluno['periodo']} e nas seguintes, sem choque de horário. "
             f"Disciplinas obrigatórias que faltam depois de {aluno['periodo']}: "
             f"{', '.join(d['disciplina'] for d in pendentes)}. ")
    if cadeias:
        texto += "Pré-requisitos que seguram a conclusão: " + "; ".join(cadeias) + ". "
    if rapido[-1][0] == lento[-1][0]:
        texto += (f"Conclusão das disciplinas obrigatórias, no mínimo, no fim de "
                  f"{rapido[-1][0]}. Plano: {_descrever(rapido)}.")
    else:
        texto += (f"A conclusão das disciplinas obrigatórias depende da oferta do campus: "
                  f"no melhor caso, se cada disciplina for ofertada em todo semestre, no fim de "
                  f"{rapido[-1][0]} (plano: {_descrever(rapido)}); no pior caso, se cada uma "
                  f"só for ofertada uma vez por ano, no semestre do seu módulo, no fim de "
                  f"{lento[-1][0]} (plano: {_descrever(lento)}).")
    if com_quebra and com_quebra[-1][0] < rapido[-1][0]:
        quebradas = [d["disciplina"] for _, ds in com_quebra for d in ds
                     if any(r in {x["codigo"] for x in ds} for r in d["prerequisitos"])]
        texto += (f" Com quebra de pré-requisito para {', '.join(quebradas)} (cursar junto "
                  f"com o pré-requisito), e se o campus ofertar as disciplinas, dá para concluir "
                  f"no fim de {com_quebra[-1][0]} (plano: {_descrever(com_quebra)}). A quebra é "
                  f"excepcional: vale, por exemplo, quando o fluxo curricular está comprometido; "
                  f"é pedida pelo SUAP no prazo do calendário e decidida pelo Colegiado; no "
                  f"máximo 2 por curso; não vale para TCC nem componentes extensionistas.")
    return texto + (" Além disso, é preciso cumprir a optativa e as atividades "
                    "complementares que estiverem pendentes.")


def resumo(aluno, pergunta=""):
    """
    Bloco de texto com a situação do aluno, que entra no prompt. Os números
    já vêm calculados; a IA só precisa escolher o que responde à pergunta.
    A previsão de conclusão (longa) só entra nas perguntas sobre formatura.
    """
    # "2026.1" é o semestre do calendário; o modelo chegou a lê-lo como "1º período do curso"
    partes = [f"Curso: {aluno['curso']}. Semestre letivo atual: {aluno['periodo']} (é o "
              "semestre do calendário, não o período do curso em que o aluno está)."]
    if aluno.get("qtd_periodos"):
        partes.append(f"Períodos letivos já cursados no curso: {aluno['qtd_periodos']}.")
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
    # Avaliações e histórico só nas perguntas sobre eles: texto que não interessa
    # à pergunta confunde o modelo pequeno (ele passou a citar o artigo errado)
    texto = _sem_acento(pergunta)
    # Dado que não veio do SUAP (falha da API ou login de antes desta função) é
    # dito à IA: sem isso ela só tem a recusa genérica para oferecer
    avaliacoes = aluno.get("avaliacoes")
    turmas = aluno.get("turmas")
    if any(p in texto for p in PALAVRAS_AVALIACOES):
        partes += _trabalhos_no_resumo(turmas)
        if avaliacoes is None:
            partes.append(NAO_CARREGADO.format("as próximas avaliações"))
        elif avaliacoes:
            partes.append("Próximas avaliações cadastradas no SUAP:")
            for a in avaliacoes:
                detalhes = ", ".join(x for x in (a["descricao"], a["etapa"] and
                                                 f"etapa {a['etapa']}") if x)
                partes.append(f"- {a['data'] or 'sem data'}: {a['tipo']} de {a['disciplina']}"
                              + (f" ({detalhes})" if detalhes else "") + ".")
        else:
            partes.append("Próximas avaliações: nenhuma cadastrada no SUAP pelos professores.")
    if any(p in texto for p in PALAVRAS_TURMAS) and not turmas:
        partes.append(NAO_CARREGADO.format("os horários e as turmas do período")
                      if turmas is None else
                      "Turmas do período: o SUAP não devolveu nenhuma turma para este período.")
    elif any(p in texto for p in PALAVRAS_TURMAS):
        partes.append("Turmas do período (horário, sala, professores, aulas e materiais):")
        for t in turmas:
            linha = f"- {t['disciplina']}: horário {horario_por_extenso(t['horario']) or 'não informado'}"
            if t["locais"]:
                linha += f"; local: {', '.join(t['locais'])}"
            if t["professores"]:
                linha += f"; professor(es): {', '.join(p for p in t['professores'] if p)}"
            aulas = [a for a in t["aulas"] if a["conteudo"]][-3:]
            if aulas:
                linha += "; últimas aulas registradas: " + "; ".join(
                    f"{a['data']}: {a['conteudo'][:150]}" for a in aulas)
            if t["materiais"]:
                linha += "; materiais: " + "; ".join(
                    f"{m['descricao'][:100]} ({m['data']})" for m in t["materiais"][-5:])
            partes.append(linha + ".")
    historico = aluno.get("historico") or []
    if historico and any(p in texto for p in PALAVRAS_HISTORICO):
        partes.append("Disciplinas de períodos anteriores: " + "; ".join(
            f"{d['nome']} ({d['periodo']}, {d['situacao']}"
            + (f", média {_br(d['media'])}" if d.get("media") is not None else "") + ")"
            for d in historico) + ".")
    sobre_conclusao = any(p in _sem_acento(pergunta) for p in PALAVRAS_CONCLUSAO)
    previsao = previsao_conclusao(aluno) if sobre_conclusao else None
    if previsao:
        partes.append(f"Previsão de conclusão: {previsao}")
    return "\n".join(partes)


def _trabalhos_no_resumo(turmas):
    """Linhas do resumo com os trabalhos das turmas virtuais (prazo aberto ou encerrado)."""
    if not turmas or all(t.get("trabalhos") is None for t in turmas):
        # Login de antes desta função, ou o SUAP não respondeu
        return [NAO_CARREGADO.format("os trabalhos das turmas virtuais")] if turmas is not None else []
    trabalhos = [(t["disciplina"], x) for t in turmas for x in t.get("trabalhos") or []]
    if not trabalhos:
        return ["Trabalhos nas turmas virtuais: nenhum cadastrado no SUAP pelos professores."]
    return ["Trabalhos cadastrados nas turmas virtuais do SUAP:"] + [
        f"- {disciplina}: {x['titulo'] or 'sem título'}, prazo de entrega "
        f"{x['prazo'] or 'não informado'} "
        f"({'prazo encerrado' if x['expirado'] else 'prazo aberto'})." for disciplina, x in trabalhos]


def _sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                   if unicodedata.category(c) != "Mn")


PALAVRAS_HISTORICO = ["historico", "cursei", "ja fiz", "paguei", "reprovei", "reprovacoes",
                      "desempenho", "melhor nota", "pior nota", "maior nota", "menor nota",
                      "melhor media", "pior media", "maior media", "menor media",
                      "ja fui aprovad", "ja fui reprovad", "periodos anteriores",
                      "semestre passado", "periodo passado"]
NAO_CARREGADO = ("O sistema não conseguiu carregar do SUAP {} nesta sessão. Diga isso ao aluno "
                 "e sugira sair e entrar de novo no SUAP pelo assistente.")
PALAVRAS_AVALIACOES = ["prova", "avaliac", "trabalho", "seminario", "teste", "entrega"]
PALAVRAS_TURMAS = ["horario", "que aula", "minhas aulas", "minha aula", "proxima aula",
                   "ultima aula", "aula de hoje", "aula de amanha", "aulas de", "tenho aula",
                   "amanha", "hoje", "sala", "onde", "que horas", "professor", "material",
                   "conteudo", "assunto", "foi dado", "segunda", "terca", "quarta", "quinta",
                   "sexta", "sabado"]
PALAVRAS_PESSOAIS = ["falta", "nota", "media", "exame", "frequencia", "ira", "reprov",
                     "aprov", "minha", "meu ", "meus", "minhas", "horas complementares",
                     "prova", "avaliac", "trabalho", "seminario", "historico", "cursei",
                     "paguei", "pedido", "requeriment", "horario", "aula", "sala",
                     "professor", "material", "conteudo", "amanha", "hoje", "desempenho"]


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

def _em(dias):
    """Data de hoje mais `dias`, como 'dd/mm/aaaa': o aluno fictício sempre tem
    avaliações pela frente e aulas recentes, seja qual for o dia em que a demonstração roda."""
    return (datetime.date.today() + datetime.timedelta(days=dias)).strftime("%d/%m/%Y")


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
        "avaliacoes": [
            {"disciplina": "Engenharia de Software I", "tipo": "Prova", "descricao": "",
             "data": _em(9), "etapa": "2"},
            {"disciplina": "Banco de Dados II", "tipo": "Trabalho",
             "descricao": "Projeto final", "data": _em(16), "etapa": "2"},
        ],
        "turmas": [
            {"disciplina": "Banco de Dados II", "horario": "2N12 / 4N12", "locais": ["Sala B-12"],
             "professores": ["Professora fictícia A"],
             "aulas": [{"data": _em(-2), "conteudo": "Gatilhos e procedimentos armazenados"}],
             "materiais": [{"data": _em(-2), "descricao": "Slides - Gatilhos"}],
             "trabalhos": [{"titulo": "Modelagem do banco do projeto final", "prazo": _em(6),
                            "expirado": False, "etapa": "2"}]},
            {"disciplina": "Engenharia de Software I", "horario": "3N34 / 5N34",
             "locais": ["Laboratório 3"], "professores": ["Professor fictício B"],
             "aulas": [], "materiais": []},
            {"disciplina": "Programação Orientada a Objetos", "horario": "6N1234",
             "locais": ["Laboratório 5"], "professores": ["Professor fictício C"],
             "aulas": [{"data": _em(-4), "conteudo": "Herança e polimorfismo"}],
             "materiais": []},
        ],
        "historico": [
            {**_d("Programação Estruturada", 80, 6, [8.0, 8.5], "Aprovado"), "periodo": "2025.2"},
            {**_d("Banco de Dados I", 60, 4, [7.0, 7.5], "Aprovado"), "periodo": "2025.2"},
        ],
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
        "avaliacoes": [],
        "turmas": [
            {"disciplina": d, "horario": h, "locais": [sala], "professores": [],
             "aulas": [], "materiais": []}
            for d, h, sala in [("Estrutura de Dados", "2N1234", "Laboratório 2"),
                               ("Banco de Dados I", "3N12 / 5N12", "Sala B-10"),
                               ("Sistemas Operacionais", "4N34", "Sala B-11"),
                               ("Programação Web I", "6N1234", "Laboratório 4")]],
    },
}


def _estrutura(valor):
    """Só os nomes dos campos e os tipos, sem os valores (para não expor dados pessoais)."""
    if isinstance(valor, dict):
        return {k: _estrutura(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_estrutura(valor[0])] if valor else []
    return type(valor).__name__


def diagnosticar(token):
    """Mostra o que cada endpoint devolve: código HTTP e estrutura, sem os dados."""
    def tentar(caminho):
        r = httpx.get(f"{config.SUAP_URL}/api/{caminho}", timeout=30,
                      headers={"Authorization": f"Bearer {token}"})
        corpo = r.json() if "json" in r.headers.get("content-type", "") else r.text[:200]
        print(f"{r.status_code}  {caminho}")
        if r.status_code == 200:
            print(f"     {_estrutura(corpo)}")
        else:
            print(f"     {corpo if isinstance(corpo, str) else _estrutura(corpo)}")
        return r.status_code, corpo

    tentar("ensino/meus-dados-aluno/")
    _, periodos = tentar("ensino/meus-periodos-letivos/")
    for p in periodos.get("results", []) if isinstance(periodos, dict) else []:
        ano, per = p["ano_letivo"], p["periodo_letivo"]
        tentar(f"ensino/meu-boletim/{ano}/{per}/")
        for semestre in (f"{ano}.{per}", f"{ano}{per}"):
            codigo, corpo = tentar(f"ensino/disciplinas/{semestre}/")
            if codigo == 200 and corpo.get("results"):
                d = corpo["results"][0]
                # Os tipos são rótulos fixos do SUAP (não são dados pessoais)
                print(f"     tipos das notas: {[n.get('tipo') for n in d.get('notas') or []]}")
                print(f"     tipos das medias: {[m.get('tipo') for m in d.get('medias') or []]}")
                print(f"     situacao.status: {(d.get('situacao') or {}).get('status')}")
    tentar("ensino/requisitos-conclusao/")
    tentar("ensino/minhas-proximas-avaliacoes/")
    atual = max(periodos.get("results", []), key=lambda p: (p["ano_letivo"], p["periodo_letivo"]),
                default=None) if isinstance(periodos, dict) else None
    if atual:
        codigo, corpo = tentar(f"ensino/minhas-turmas-virtuais/{atual['ano_letivo']}/"
                               f"{atual['periodo_letivo']}/")
        if codigo == 200 and corpo.get("results"):
            # O formato do código de horário não é dado pessoal (ex.: "2N12 / 4N34")
            print(f"     horário (formato): {re.sub(r'[0-9]', '9', corpo['results'][0].get('horarios_de_aula') or '')}")
            tentar(f"ensino/minha-turma-virtual/{corpo['results'][0]['id']}/")
            tentar(f"ensino/diarios/{corpo['results'][0]['id']}/trabalhos/")


def main():
    parser = argparse.ArgumentParser(description="Mostra a situação do aluno vinda do SUAP.")
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--usuario", help="matrícula no SUAP (a senha é pedida)")
    grupo.add_argument("--demo", choices=list(PERFIS_DEMO), help="aluno fictício")
    parser.add_argument("--diagnostico", action="store_true",
                        help="com --usuario: mostra o que a API devolve, sem os dados")
    parser.add_argument("--matriz", action="store_true",
                        help="com --usuario: mostra como cada disciplina foi reconhecida na matriz")
    args = parser.parse_args()
    if args.diagnostico and args.usuario:
        diagnosticar(entrar(args.usuario, getpass.getpass("Senha do SUAP: ")))
        return
    if args.matriz and args.usuario:
        aluno = carregar_aluno(entrar(args.usuario, getpass.getpass("Senha do SUAP: ")))
        for nome, matriz in carregar_matrizes().items():
            print(f"== Matriz {nome}")
            for d in aluno["historico"] + aluno["disciplinas"]:
                codigo = _codigo(d, matriz)
                print(f"  {d.get('periodo', aluno['periodo'])}  {d['situacao']:<25} "
                      f"{codigo or '??':>3}  {d['nome']}")
        print(previsao_conclusao(aluno))
        return
    if args.demo:
        aluno = PERFIS_DEMO[args.demo]
    else:
        aluno = carregar_aluno(entrar(args.usuario, getpass.getpass("Senha do SUAP: ")))
    print(resumo(aluno))


if __name__ == "__main__":
    main()
