"""
Ingestão dos documentos: PDF -> texto -> chunks -> banco vetorial (ChromaDB).

Etapas:
  1. Extrair o texto de cada página do PDF (com PyMuPDF), corrigindo
     problemas de extração e removendo cabeçalhos/rodapés repetidos.
  2. Quebrar o texto em "chunks" (pedaços), de preferência um por ARTIGO.
  3. Gerar o embedding (vetor) de cada chunk e guardar no ChromaDB.

Uso:
    python src/ingest.py                      # processa todos os PDFs de data/pdfs
    python src/ingest.py rn180_2023_tcc.pdf   # processa só um arquivo
"""

import argparse
import csv
import json
import re
import unicodedata
from collections import Counter

import config  # primeiro: ativa o modo offline do modelo, se já baixado

import chromadb
import pymupdf
from sentence_transformers import SentenceTransformer

# --- Expressões regulares usadas para reconhecer a estrutura das normas -----

# Início de artigo: "Art. 1º", "Art. 12", "Art. 12-A", "Art. 1o".
# O "^" exige que "Art." esteja no COMEÇO da linha; assim, uma menção
# como "conforme o Art. 5º" no meio de uma frase não quebra o chunk.
RE_ARTIGO = re.compile(r"^\s*Art\.?\s*(\d+)\s*(?:[º°o]|\.)?\s*(?:-\s*([A-Z])\b)?")

# Títulos de capítulo e seção, ex.: "CAPÍTULO III", "Seção II", "Subseção I"
RE_CAPITULO = re.compile(r"^\s*(CAP[ÍI]TULO|T[ÍI]TULO)\s+[IVXLC]+\b")
RE_SECAO = re.compile(r"^\s*(SE[ÇC][ÃA]O|Se[çc][ãa]o)\s+[IVXLC]+\b")
RE_SUBSECAO = re.compile(r"^\s*(SUBSE[ÇC][ÃA]O|Subse[çc][ãa]o)\s+[IVXLC]+\b")

# Linha que marca o início de um anexo, ex.: "ANEXO", "ANEXO I" ou
# "ANEXO I - QUADRO DE ATIVIDADES COMPLEMENTARES"
RE_ANEXO = re.compile(r"^\s*ANEXO(\s+[IVXLC]+)?\s*([-–—:]\s*[^a-z]*)?$")

# Ligaduras tipográficas (um único caractere que representa duas ou três letras)
LIGADURAS = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"}


# =============================================================================
# 1. EXTRAÇÃO DO TEXTO
# =============================================================================

def carregar_catalogo():
    """Lê data/documentos.csv, que diz o nome oficial de cada PDF."""
    with open(config.ARQUIVO_DOCUMENTOS, encoding="utf-8") as f:
        return {linha["arquivo"]: linha for linha in csv.DictReader(f)}


def rotulo_curso(info):
    """'Curso (Campus)' para os PPCs; vazio para as normas que valem para todos os cursos."""
    return f"{info['curso']} ({info['campus']})" if info.get("curso") else ""


def linhas_da_tabela(pagina, tabela, memoria, continuacao):
    """
    Converte uma tabela do PDF em linhas de texto.

    Cada linha de dados vira "COLUNA: valor; COLUNA: valor", para o modelo
    saber o que é cada valor mesmo que o chunk não contenha o cabeçalho
    (ex.: "CAMPUS: TERESINA CENTRAL; INÍCIO 2026/1: 02/02/2026").

    `memoria` guarda o cabeçalho entre páginas: uma tabela que continua na
    página seguinte (`continuacao=True`) não repete o cabeçalho, então
    reaproveitamos o anterior.
    """
    if not continuacao:
        memoria.clear()   # tabela nova: esquece o cabeçalho da anterior
    palavras = pagina.get_text("words")

    def palavras_em(retangulo):
        """Palavras cujo centro está dentro do retângulo."""
        r = pymupdf.Rect(retangulo)
        return [p for p in palavras
                if r.contains(pymupdf.Point((p[0] + p[2]) / 2, (p[1] + p[3]) / 2))]

    def juntar(lista_de_palavras):
        return " ".join(texto for _, texto in montar_linhas(lista_de_palavras))

    linhas = [[juntar(palavras_em(c)) if c else "" for c in linha.cells]
              for linha in tabela.rows]
    n_colunas = len(linhas[0])

    # Células mescladas na 1ª coluna (ex.: o "Eixo", que vale para várias
    # linhas). O PyMuPDF marca essas posições como vazias; procuramos o texto
    # (a) numa célula mesclada que cubra a linha ou (b) em palavras da 1ª
    # coluna que não caíram em nenhuma célula (trecho da tabela sem bordas).
    coluna0 = next((pymupdf.Rect(l.cells[0]) for l in tabela.rows if l.cells[0]), None)
    if coluna0 is not None and n_colunas > 1:
        celulas_todas = [pymupdf.Rect(c) for c in tabela.cells if c]
        x_meio = (coluna0.x0 + coluna0.x1) / 2
        orfas = [p for p in palavras_em(tabela.bbox)
                 if coluna0.x0 <= (p[0] + p[2]) / 2 <= coluna0.x1
                 and not any(r.contains(pymupdf.Point((p[0] + p[2]) / 2, (p[1] + p[3]) / 2))
                             for r in celulas_todas)]
        for i, linha in enumerate(tabela.rows):
            if linha.cells[0] is None and any(linhas[i][1:]):
                y_meio = (linha.bbox[1] + linha.bbox[3]) / 2
                mescladas = [r for r in celulas_todas
                             if r.x0 <= x_meio <= r.x1 and r.y0 <= y_meio <= r.y1]
                if mescladas:
                    linhas[i][0] = juntar(palavras_em(mescladas[0]))
                elif orfas:
                    linhas[i][0] = juntar(orfas)

    # Tabela do tipo "ficha" (rótulo: valor), como as fichas de disciplina do
    # PPC: a 1ª coluna tem rótulos terminados em ":". Não tem cabeçalho;
    # cada linha já se explica sozinha ("Ementa: | Estruturas de ...").
    rotulos = [l[0] for l in linhas if l[0]]
    if rotulos and sum(r.endswith(":") for r in rotulos) >= len(rotulos) / 2:
        memoria.clear()
        return [" | ".join(c for c in l if c) for l in linhas if any(l)]

    cabecalho = memoria.get("cabecalho")
    resultado = []
    if cabecalho and n_colunas <= len(cabecalho):
        # Continuação da tabela anterior (sem cabeçalho próprio). Se tiver
        # menos colunas, é porque a 1ª coluna ficou vazia nesta página:
        # completamos com o último valor dela.
        faltando = len(cabecalho) - n_colunas
        dados = [[memoria.get("primeira_coluna", "")] * faltando + l if faltando == 1 else l
                 for l in linhas]
        cabecalho = cabecalho[-len(dados[0]):]
    else:
        # Tabela nova: o cabeçalho é a primeira linha completamente
        # preenchida entre as duas primeiras. O que vem antes dela
        # (ex.: um título "1º SEMESTRE") entra como texto simples.
        dados = linhas
        cabecalho = None
        for i, celulas in enumerate(linhas[:2]):
            if all(celulas) and n_colunas > 1:
                cabecalho = celulas
                resultado += [" | ".join(c for c in anterior if c) for anterior in linhas[:i]]
                dados = linhas[i + 1:]
                memoria["cabecalho"] = cabecalho
                break

    for celulas in dados:
        if celulas == cabecalho:
            continue   # cabeçalho repetido na página nova
        # Célula mesclada na primeira coluna (ex.: o "Eixo" vale para várias
        # linhas): repetimos o valor de cima, para cada linha fazer sentido sozinha
        if n_colunas > 1 and not celulas[0] and any(celulas[1:]):
            celulas[0] = memoria.get("primeira_coluna", "")
        elif celulas[0]:
            memoria["primeira_coluna"] = celulas[0]

        if cabecalho:
            pares = [f"{titulo}: {valor}" for titulo, valor in zip(cabecalho, celulas) if valor]
            resultado.append("; ".join(pares))
        else:
            resultado.append(" | ".join(c for c in celulas if c))
    return [r for r in resultado if r.strip()]


def montar_linhas(palavras):
    """
    Reconstrói as linhas de texto a partir das palavras e de suas posições.

    Não usamos as quebras de linha do próprio PDF porque, em texto
    justificado, ele às vezes coloca cada palavra numa "linha" separada
    (ex.: "Art." / "96." / "A" / "verificação"), o que esconderia o início
    do artigo. Aqui, palavras na mesma altura da página formam uma linha.
    """
    palavras = sorted(palavras, key=lambda p: p[3])   # p[3] = base da palavra (y1)
    grupos = []
    for p in palavras:
        if grupos and abs(p[3] - grupos[-1][-1][3]) <= 3:
            grupos[-1].append(p)
        else:
            grupos.append([p])

    linhas = []
    for grupo in grupos:
        grupo.sort(key=lambda p: p[0])                 # da esquerda para a direita
        unicas = []
        for p in grupo:
            # "Falso negrito": o PDF desenha a mesma palavra duas vezes,
            # quase no mesmo lugar. Mantemos só uma cópia.
            if not any(p[4] == u[4] and abs(p[0] - u[0]) < 2 for u in unicas):
                unicas.append(p)
        linhas.append((grupo[0][1], " ".join(p[4] for p in unicas)))
    return linhas


def extrair_paginas(caminho_pdf):
    """
    Extrai as linhas de cada página.

    Retorna uma lista de dicionários {pagina, texto, zona}, em que zona indica
    se a linha está no topo ("cabecalho"), no fim ("rodape") ou no meio da página.
    """
    linhas = []
    memoria_tabelas = {}   # cabeçalho de tabela que continua de uma página para outra
    with pymupdf.open(caminho_pdf) as doc:
        for numero, pagina in enumerate(doc, start=1):
            altura = pagina.rect.height
            tabelas = pagina.find_tables().tables
            areas_tabelas = [pymupdf.Rect(t.bbox) for t in tabelas]

            # Agrupa as palavras por bloco (parágrafo), ignorando as que estão
            # dentro de tabelas, pois o texto das tabelas é tratado à parte.
            # Cada palavra é (x0, y0, x1, y1, texto, nº do bloco, ...).
            blocos = {}
            for p in pagina.get_text("words"):
                centro = pymupdf.Point((p[0] + p[2]) / 2, (p[1] + p[3]) / 2)
                if not any(area.contains(centro) for area in areas_tabelas):
                    blocos.setdefault(p[5], []).append(p)

            # Cada item é (posição vertical, zona, lista de linhas)
            itens = []
            for palavras in blocos.values():
                y0 = min(p[1] for p in palavras)
                y1 = max(p[3] for p in palavras)
                if y0 < altura * 0.12:
                    zona = "cabecalho"
                elif y1 > altura * 0.92:
                    zona = "rodape"
                else:
                    zona = "meio"
                itens.append((y0, zona, [texto for _, texto in montar_linhas(palavras)]))

            for tabela, area in zip(tabelas, areas_tabelas):
                # É a continuação de uma tabela se começa no topo desta página
                # e a anterior terminou no fim da página anterior
                continuacao = (memoria_tabelas.get("pagina") == numero - 1
                               and memoria_tabelas.get("y_fim", 0) > altura * 0.7
                               and area.y0 < altura * 0.25)
                itens.append((area.y0, "meio",
                              linhas_da_tabela(pagina, tabela, memoria_tabelas, continuacao)))
                memoria_tabelas.update(pagina=numero, y_fim=area.y1)

            itens.sort(key=lambda item: item[0])   # ordem de leitura: de cima para baixo
            for _, zona, textos in itens:
                for texto in textos:
                    texto = " ".join(texto.split())   # normaliza espaços
                    if not texto:
                        continue
                    # Linha repetida logo em seguida (outro efeito do falso negrito)
                    if linhas and linhas[-1]["pagina"] == numero and linhas[-1]["texto"] == texto:
                        continue
                    linhas.append({"pagina": numero, "texto": texto, "zona": zona})
    return linhas


# Caracteres que não deveriam aparecer entre duas letras minúsculas: uma
# maiúscula (o "B" de "InsBtuto") ou um símbolo (o "[" de "cien[ficos")
SUSPEITOS = r"A-Z\[\]{}\\^`|~@#$&*<>=+"
RE_LETRA_SUSPEITA = re.compile(rf"(?<=[a-zà-ÿ])([{SUSPEITOS}])(?=[a-zà-ÿ])")
RE_PALAVRA = re.compile(r"[^\W\d_]+")
RE_PALAVRA_QUEBRADA = re.compile(rf"[^\W\d_]*[a-zà-ÿ](?:[{SUSPEITOS}][a-zà-ÿ][^\W\d_]*)+")

# O que a letra "errada" pode estar representando
CANDIDATOS_LIGADURA = ["ti", "tí", "fi", "fí", "ft", "tt"]

# Pares de consoantes que podem começar uma palavra em português (e siglas
# comuns). Uma palavra como "Bver" começa com um par impossível: é ligadura.
VOGAIS = set("aeiouáéíóúâêôãõà")
INICIOS_VALIDOS = {"bl", "br", "cl", "cr", "ch", "dr", "fl", "fr", "gl", "gr", "gn",
                   "pl", "pr", "ps", "pn", "tr", "tl", "vr", "ph", "th", "sh", "wh"}


def montar_vocabulario(lista_de_linhas):
    """
    Palavras (em minúsculas) que aparecem SEM defeito nos textos, com quantas
    vezes aparecem. A contagem desempata as correções: "científica" é muito
    mais frequente que o erro de digitação "cientifica" de algum PPC.
    """
    vocabulario = Counter()
    for linhas in lista_de_linhas:
        for linha in linhas:
            for palavra in RE_PALAVRA.findall(linha["texto"]):
                if not RE_LETRA_SUSPEITA.search(palavra):
                    vocabulario[palavra.lower()] += 1
    return vocabulario


def corrigir_ligaduras(linhas, vocabulario):
    """
    Corrige problemas de extração encontrados nos PDFs do IFPI.

    1) Ligaduras "ﬁ", "ﬂ" etc. viram as letras normais.
    2) Em alguns PDFs, ligaduras como "ti", "tí" e "fí" são extraídas como UMA
       letra maiúscula: "InsBtuto" (Instituto), "cienWfica" (científica),
       "beneZcio" (benefício). A letra muda de um PDF para outro. Para cada
       maiúscula que aparece no meio de palavras minúsculas, testamos as
       substituições possíveis e ficamos com a que transforma as palavras
       quebradas em palavras que existem, corretas, em algum dos documentos.
       Assim, um caso legítimo como "eSocial" não é alterado.
    Retorna um dicionário {letra: substituição} com o que foi corrigido.
    """
    for linha in linhas:
        for errado, certo in LIGADURAS.items():
            linha["texto"] = linha["texto"].replace(errado, certo)

    # Palavras quebradas, agrupadas pela letra suspeita
    quebradas = {}
    for linha in linhas:
        for palavra in RE_PALAVRA_QUEBRADA.findall(linha["texto"]):
            for m in RE_LETRA_SUSPEITA.finditer(palavra):
                quebradas.setdefault(m.group(1), set()).add(palavra)

    correcoes = {}
    for letra, palavras in quebradas.items():
        def corrigir(candidato, p):
            return RE_LETRA_SUSPEITA.sub(lambda m: candidato if m.group(1) == letra
                                         else m.group(1), p).lower()

        def acertos(candidato):
            return sum(1 for p in palavras if corrigir(candidato, p) in vocabulario)

        def frequencia(candidato):
            return sum(vocabulario[corrigir(candidato, p)] for p in palavras)

        # Mais palavras consertadas; no empate, as palavras resultantes mais frequentes
        melhor = max(CANDIDATOS_LIGADURA, key=lambda c: (acertos(c), frequencia(c)))
        # Exige que a troca "conserte" pelo menos 30% das palavras dessa letra
        if acertos(melhor) >= max(1, 0.3 * len(palavras)):
            correcoes[letra] = melhor

    for letra, substituto in correcoes.items():
        padrao = re.compile(f"(?<=[a-zà-ÿ]){re.escape(letra)}(?=[a-zà-ÿ])")
        # Palavra com inicial maiúscula, ex.: "ADvidades" (Atividades). Aqui
        # só trocamos se o resultado existir no vocabulário, para não
        # estragar siglas como "CDs".
        padrao_inicio = re.compile(rf"\b([A-ZÀ-Ý]){re.escape(letra)}([a-zà-ÿ][^\W\d_]*)")

        def trocar_inicio(m):
            palavra = m.group(1) + substituto + m.group(2)
            return palavra if palavra.lower() in vocabulario else m.group(0)

        # Ligadura no começo da palavra, ex.: "Bver" (tiver), "Bpo" (tipo).
        # Troca se a palavra corrigida existe no vocabulário OU se o começo é
        # impossível em português (nenhuma palavra começa com "bv", "bp"...).
        padrao_comeco = re.compile(rf"(?<![^\W\d_]){re.escape(letra)}([a-zà-ÿ]+)")

        def trocar_comeco(m):
            palavra = substituto + m.group(1)
            inicio = (letra + m.group(1)[0]).lower()
            impossivel = (letra.isalpha() and inicio[0] not in VOGAIS
                          and inicio[1] not in VOGAIS and inicio not in INICIOS_VALIDOS)
            if impossivel or (m.group(0).lower() not in vocabulario and palavra in vocabulario):
                return palavra
            return m.group(0)

        for linha in linhas:
            linha["texto"] = padrao.sub(substituto, linha["texto"])
            linha["texto"] = padrao_inicio.sub(trocar_inicio, linha["texto"])
            linha["texto"] = padrao_comeco.sub(trocar_comeco, linha["texto"])
    return correcoes


def remover_repetidos(linhas):
    """
    Remove cabeçalhos e rodapés: linhas no topo/fim da página que se repetem
    em pelo menos metade das páginas (ex.: "Ministério da Educação").
    Números são trocados por "#" na comparação, para pegar "Página 3 de 10".
    """
    total_paginas = len({l["pagina"] for l in linhas})
    if total_paginas < 3:
        return linhas

    def chave(texto):
        return re.sub(r"\d+", "#", texto)

    paginas_por_chave = {}
    for l in linhas:
        if l["zona"] != "meio":
            paginas_por_chave.setdefault(chave(l["texto"]), set()).add(l["pagina"])

    repetidas = {k for k, pags in paginas_por_chave.items() if len(pags) >= total_paginas / 2}
    return [l for l in linhas
            if not (l["zona"] != "meio" and (chave(l["texto"]) in repetidas
                                             or l["texto"].isdigit()))]


# Linhas do carimbo de assinatura eletrônica do SUAP
RE_SUAP = re.compile(r"Documento assinado eletronicamente|emitido pelo SUAP|"
                     r"autenticar-documento|^Código (Verificador|de Autenticação)|"
                     r", em \d{2}/\d{2}/\d{4} \d{2}:\d{2}")
# Linhas de sumário, com pontilhado até o número da página: "Seção I ....... 14"
RE_SUMARIO = re.compile(r"\.{5,}|…{2,}|^SUMÁRIO$")


def remover_ruido(linhas):
    """
    Remove linhas que não fazem parte do conteúdo normativo:
    - a assinatura do fim da resolução (o nome, todo em maiúsculas, e o
      cargo logo abaixo, ex.: "PAULO BORGES DA CUNHA" / "Presidente do CONSUP");
    - o carimbo de assinatura eletrônica do SUAP;
    - o sumário (que, se ficasse, seria confundido com títulos de seção).

    O carimbo do SUAP marca o fim do texto da resolução: o que vem depois
    é o anexo (ex.: o PPC aprovado pela resolução). Por isso marcamos a
    primeira linha após o carimbo com "apos_assinatura".
    """
    cargo = re.compile(r"^(Presidente|Presidenta|Reitor|Reitora)\b.{0,40}$")
    remover, suap = set(), set()
    for i, l in enumerate(linhas):
        if RE_SUAP.search(l["texto"]):
            suap.add(i)
        elif RE_SUMARIO.search(l["texto"]):
            remover.add(i)
        elif cargo.match(l["texto"]):
            remover.add(i)
            if i and re.fullmatch(r"[A-ZÀ-Ý .]{5,}", linhas[i - 1]["texto"]):
                remover.add(i - 1)

    resultado, depois_do_carimbo = [], False
    for i, l in enumerate(linhas):
        if i in suap:
            depois_do_carimbo = True
        elif i not in remover:
            if depois_do_carimbo:
                l["apos_assinatura"] = True
                depois_do_carimbo = False
            resultado.append(l)
    return resultado


# =============================================================================
# 2. CHUNKING (divisão em pedaços)
# =============================================================================

def dividir_por_linhas(linhas, contar_tokens):
    """
    Junta linhas em blocos de até MAX_TOKENS_CHUNK tokens, com sobreposição
    de ~SOBREPOSICAO_TOKENS tokens entre um bloco e o seguinte (as últimas
    linhas de um bloco se repetem no começo do próximo, para não perder
    contexto na "emenda"). Nunca corta uma linha no meio, exceto se a
    própria linha for maior que o limite.
    """
    # Quebra linhas gigantes em pedaços de palavras
    pecas = []
    for l in linhas:
        if contar_tokens(l["texto"]) <= config.MAX_TOKENS_CHUNK:
            pecas.append(l)
            continue
        palavras, atual = l["texto"].split(), []
        for palavra in palavras:
            atual.append(palavra)
            if contar_tokens(" ".join(atual)) > config.MAX_TOKENS_CHUNK * 0.8:
                pecas.append({**l, "texto": " ".join(atual)})
                atual = []
        if atual:
            pecas.append({**l, "texto": " ".join(atual)})

    blocos, atual, tokens_atual = [], [], 0
    for peca in pecas:
        n = contar_tokens(peca["texto"])
        if atual and tokens_atual + n > config.MAX_TOKENS_CHUNK:
            blocos.append(atual)
            # Sobreposição: reaproveita as últimas linhas do bloco anterior
            sobra, tokens_sobra = [], 0
            for anterior in reversed(atual):
                t = contar_tokens(anterior["texto"])
                if tokens_sobra + t > config.SOBREPOSICAO_TOKENS:
                    break
                sobra.insert(0, anterior)
                tokens_sobra += t
            atual, tokens_atual = sobra, tokens_sobra
        atual.append(peca)
        tokens_atual += n
    if atual:
        blocos.append(atual)
    return blocos


def segmentar(linhas, contar_tokens):
    """
    Percorre as linhas do documento e monta os chunks.

    - Cada ARTIGO vira um chunk (ou mais, se for longo demais).
    - Texto fora de artigos (preâmbulo, anexos sem artigos, tabelas) é
      dividido em blocos de tamanho fixo com sobreposição.
    - Guardamos em que capítulo/seção cada artigo está, porque isso dá
      contexto à busca (ex.: a seção "Do Trancamento de Matrícula").
    """
    estado = {"parte": "Resolução", "capitulo": "", "secao": "", "secao_base": ""}
    chunks = []
    artigo = None          # artigo em construção: {"numero", "linhas"}
    soltas = []            # linhas fora de qualquer artigo
    ultimo_numero = 0
    esperando_titulo = None  # "capitulo"/"secao" quando o título vem na linha seguinte

    def fechar(linhas_do_trecho, numero_artigo):
        """Transforma as linhas acumuladas em um ou mais chunks."""
        if not linhas_do_trecho:
            return
        texto_total = " ".join(l["texto"] for l in linhas_do_trecho)
        if not numero_artigo and contar_tokens(texto_total) < 15:
            return  # ignora restos muito curtos, como uma assinatura solta
        for bloco in dividir_por_linhas(linhas_do_trecho, contar_tokens):
            chunks.append({
                "parte": estado["parte"],
                "capitulo": estado["capitulo"],
                "secao": estado["secao"],
                "artigo": numero_artigo or "",
                "pagina": bloco[0]["pagina"],
                "pagina_fim": bloco[-1]["pagina"],
                "texto": "\n".join(l["texto"] for l in bloco),
            })

    def fechar_tudo():
        nonlocal artigo, soltas
        if artigo:
            fechar(artigo["linhas"], artigo["numero"])
            artigo = None
        fechar(soltas, None)
        soltas = []

    for i, linha in enumerate(linhas):
        texto = linha["texto"]

        # Depois da assinatura da resolução, começa o anexo
        if linha.get("apos_assinatura") and estado["parte"] == "Resolução":
            fechar_tudo()
            estado.update(parte="Anexo", capitulo="", secao="", secao_base="")
            ultimo_numero = 0
            esperando_titulo = None

        # Título de capítulo/seção que veio na linha seguinte ao "CAPÍTULO X"
        if esperando_titulo:
            if not RE_ARTIGO.match(texto) and len(texto) < 120:
                if esperando_titulo == "capitulo":
                    estado["capitulo"] += " – " + texto
                else:
                    estado["secao"] += " – " + texto
                    if esperando_titulo == "secao":   # subseção não muda a seção-base
                        estado["secao_base"] = estado["secao"]
                esperando_titulo = None
                continue
            esperando_titulo = None

        # Início de anexo
        m_anexo = RE_ANEXO.match(texto)
        if m_anexo:
            fechar_tudo()
            parte = "Anexo" + (m_anexo.group(1) or "")      # ex.: "Anexo I"
            estado.update(parte=parte, capitulo="", secao="", secao_base="")
            ultimo_numero = 0
            if m_anexo.group(2):        # o título do anexo fica no texto, como contexto
                soltas.append(linha)
            continue

        # Capítulo / seção / subseção
        if len(texto) < 120 and (RE_CAPITULO.match(texto) or RE_SECAO.match(texto)
                                 or RE_SUBSECAO.match(texto)):
            fechar_tudo()
            if RE_CAPITULO.match(texto):
                estado.update(capitulo=texto, secao="", secao_base="")
                chave = "capitulo"
            elif RE_SUBSECAO.match(texto):
                estado["secao"] = (estado["secao_base"] + " / " + texto).strip(" /")
                chave = "subsecao"
            else:
                estado.update(secao=texto, secao_base=texto)
                chave = "secao"
            # Se a linha é só "CAPÍTULO III", o nome ("DA MATRÍCULA") vem na próxima
            if re.fullmatch(r"\s*\S+\s+[IVXLC]+\s*[-–—]?\s*", texto):
                esperando_titulo = chave
            continue

        # Início de artigo?
        m = RE_ARTIGO.match(texto)
        if m:
            numero, sufixo = int(m.group(1)), m.group(2)
            anterior = linhas[i - 1]["texto"] if i else ""
            sequencia_normal = (
                numero == ultimo_numero + 1                    # inclui o Art. 1º
                or (numero == ultimo_numero and sufixo)        # Art. 12-A
                or (0 < ultimo_numero and ultimo_numero + 1 < numero <= ultimo_numero + 3
                    and anterior.rstrip().endswith((".", ":", ";")))
            )
            reinicio = numero == 1 and ultimo_numero > 1     # o anexo recomeça no Art. 1º
            if sequencia_normal or reinicio:
                fechar_tudo()
                if reinicio and estado["parte"] == "Resolução":
                    estado.update(parte="Anexo", capitulo="", secao="", secao_base="")
                artigo = {"numero": f"{numero}-{sufixo}" if sufixo else str(numero),
                          "linhas": [linha]}
                ultimo_numero = numero
                continue
            # Senão, é só uma menção a outro artigo que caiu no começo da linha

        if artigo:
            artigo["linhas"].append(linha)
        else:
            soltas.append(linha)

    fechar_tudo()
    return chunks


def separar_linhas_da_tabela(chunks, prefixo, titulo):
    """
    Cada linha que começa com `prefixo` (ex.: "CAMPUS:") sai do seu trecho e
    vira um trecho próprio, precedido do `titulo`; o resto fica onde estava.
    """
    resultado = []
    for chunk in chunks:
        linhas = chunk["texto"].split("\n")
        resto = [l for l in linhas if not l.startswith(prefixo)]
        if any(l.strip() for l in resto):
            resultado.append({**chunk, "texto": "\n".join(resto)})
        for linha in linhas:
            if linha.startswith(prefixo):
                valor = linha.removeprefix(prefixo).strip()
                # A linha vale só para um campus: guardado para a busca filtrar
                resultado.append({**chunk, "texto": f"{titulo} {valor}",
                                  "campus": normalizar_campus(valor.split(";")[0])})
    return resultado


def normalizar_campus(nome):
    """'Teresina Central' / 'TERESINA CENTRAL' -> 'TERESINA CENTRAL' (sem acento)."""
    sem_acento = unicodedata.normalize("NFD", nome.upper())
    return "".join(c for c in sem_acento if unicodedata.category(c) != "Mn").strip()


def trechos_das_matrizes(catalogo, arquivos):
    """
    Um trecho por módulo de cada matriz curricular de data/matrizes, citado
    como o PPC de onde ela foi transcrita (config.MATRIZES_DOS_PPCS).
    """
    trechos = []
    for nome_csv, pdf in config.MATRIZES_DOS_PPCS.items():
        if pdf not in arquivos:
            continue
        info = catalogo[pdf]
        with open(config.PASTA_MATRIZES / nome_csv, encoding="utf-8") as f:
            disciplinas = list(csv.DictReader(f))
        nomes = {d["codigo"]: d["disciplina"] for d in disciplinas}
        for modulo in sorted({d["modulo"] for d in disciplinas}, key=int):
            do_modulo = [d for d in disciplinas if d["modulo"] == modulo]
            itens = []
            for d in do_modulo:
                pre = d["prerequisitos"].split()
                requisito = ("pré-requisito: " + ", ".join(f"{r}. {nomes[r]}" for r in pre)
                             if pre else "sem pré-requisito")
                itens.append(f"{d['codigo']}. {d['disciplina']} ({d['ch']} h, {requisito})")
            total = sum(int(d["ch"]) for d in do_modulo)
            texto = (f"Matriz curricular do curso de {info['curso']}, módulo {modulo} "
                     f"({modulo}º período ou semestre do curso), disciplinas obrigatórias: "
                     + "; ".join(itens) + f". Carga horária das disciplinas do módulo: {total} h.")
            trechos.append({
                "id": f"{pdf}#matriz{modulo}", "arquivo": pdf, "documento": info["nome_citacao"],
                "curso": rotulo_curso(info), "campus": "", "parte": "Anexo", "capitulo": "",
                "secao": "Estrutura Curricular", "artigo": "",
                "pagina": int(do_modulo[0]["pagina"]), "pagina_fim": int(do_modulo[-1]["pagina"]),
                "texto": texto, "fora_do_escopo": False,
            })
    return trechos


def montar_texto_indexado(chunk, nome_documento):
    """
    Texto que de fato vira embedding: o chunk precedido de um cabeçalho com
    documento, parte, capítulo e seção. Ex.:
    "Organização Didática (RN 253/2025) | CAPÍTULO V – DA MATRÍCULA | ..."
    """
    partes = [nome_documento]
    if chunk["parte"] != "Resolução":
        partes.append(chunk["parte"])
    partes += [chunk["capitulo"], chunk["secao"]]
    cabecalho = " | ".join(p for p in partes if p)
    return cabecalho + "\n" + chunk["texto"]


# =============================================================================
# 3. INDEXAÇÃO NO CHROMADB
# =============================================================================

def abrir_colecao(recriar):
    """Abre (ou cria) a coleção no ChromaDB usando similaridade de cosseno."""
    cliente = chromadb.PersistentClient(path=str(config.PASTA_CHROMA))
    if recriar and config.NOME_COLECAO in [c.name for c in cliente.list_collections()]:
        cliente.delete_collection(config.NOME_COLECAO)
    return cliente.get_or_create_collection(
        name=config.NOME_COLECAO,
        configuration={"hnsw": {"space": "cosine"}},
        embedding_function=None,  # nós mesmos calculamos os embeddings
    )


def processar_documento(arquivo, linhas, catalogo, vocabulario, contar_tokens):
    """Executa limpeza + chunking de um PDF já extraído e salva o resultado em JSON."""
    info = catalogo.get(arquivo)
    if info is None:
        raise SystemExit(f"'{arquivo}' não está em {config.ARQUIVO_DOCUMENTOS.name}. "
                         "Adicione uma linha para ele com o nome oficial.")
    nome = info["nome_citacao"]

    correcoes = corrigir_ligaduras(linhas, vocabulario)
    linhas = remover_repetidos(linhas)
    linhas = remover_ruido(linhas)
    chunks = segmentar(linhas, contar_tokens)
    if arquivo in config.TABELAS_UMA_LINHA_POR_TRECHO:
        chunks = separar_linhas_da_tabela(chunks, *config.TABELAS_UMA_LINHA_POR_TRECHO[arquivo])

    for n, chunk in enumerate(chunks):
        chunk["id"] = f"{arquivo}#{n:04d}"
        chunk["arquivo"] = arquivo
        chunk["documento"] = nome
        # PPC vale só para um curso; normas gerais ficam com curso vazio (valem para todos)
        chunk["curso"] = rotulo_curso(info)
        # Campus só nas linhas de tabelas por campus (ex.: calendário); vazio = todos
        chunk.setdefault("campus", "")
        chunk["texto_indexado"] = montar_texto_indexado(chunk, nome)
        chunk["n_tokens"] = contar_tokens(chunk["texto"])
        chunk["fora_do_escopo"] = any(
            trecho in (chunk["secao"] or "")
            for trecho in config.SECOES_FORA_DO_ESCOPO.get(arquivo, []))

    # Salva o texto extraído e os chunks, para conferência e para o TCC
    paginas = {}
    for l in linhas:
        paginas.setdefault(l["pagina"], []).append(l["texto"])
    config.PASTA_PROCESSADOS.mkdir(parents=True, exist_ok=True)
    saida = config.PASTA_PROCESSADOS / (arquivo.removesuffix(".pdf") + ".json")
    saida.write_text(json.dumps({
        "arquivo": arquivo,
        "documento": nome,
        "titulo_oficial": info["titulo_oficial"],
        "url_fonte": info["url_fonte"],
        "ligaduras_corrigidas": correcoes,
        "paginas": [{"pagina": p, "texto": "\n".join(t)} for p, t in paginas.items()],
        "chunks": chunks,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    trocas = ", ".join(f"{letra}→{sub}" for letra, sub in correcoes.items())
    fora = sum(1 for c in chunks if c["fora_do_escopo"])
    print(f"  {arquivo}: {len(chunks)} chunks "
          f"({sum(1 for c in chunks if c['artigo'])} de artigos"
          f"{f', {fora} fora do escopo' if fora else ''}) "
          f"| ligaduras corrigidas: {trocas or 'nenhuma'}")
    # Os chunks fora do escopo ficam no JSON (para conferência), mas não no banco
    return [c for c in chunks if not c["fora_do_escopo"]]


def main():
    parser = argparse.ArgumentParser(description="Indexa os PDFs no ChromaDB.")
    parser.add_argument("arquivos", nargs="*",
                        help="PDFs de data/pdfs a processar (padrão: todos)")
    args = parser.parse_args()

    catalogo = carregar_catalogo()
    arquivos = args.arquivos or sorted(p.name for p in config.PASTA_PDFS.glob("*.pdf"))

    print(f"Carregando o modelo de embeddings {config.MODELO_EMBEDDINGS}...")
    modelo = SentenceTransformer(config.MODELO_EMBEDDINGS)

    def contar_tokens(texto):
        return len(modelo.tokenizer(texto, add_special_tokens=False,
                                    verbose=False)["input_ids"])

    # Extraímos TODOS os PDFs, mesmo processando só um: o vocabulário de
    # todos eles é usado para corrigir as ligaduras (ver corrigir_ligaduras).
    print("Extraindo o texto dos PDFs...")
    extraidos = {p.name: extrair_paginas(p) for p in sorted(config.PASTA_PDFS.glob("*.pdf"))}
    vocabulario = montar_vocabulario(extraidos.values())

    print("Limpando e dividindo os documentos:")
    todos = []
    for arquivo in arquivos:
        if arquivo not in extraidos:
            raise SystemExit(f"Arquivo não encontrado em {config.PASTA_PDFS}: {arquivo}")
        todos += processar_documento(arquivo, extraidos[arquivo], catalogo,
                                     vocabulario, contar_tokens)

    matrizes = trechos_das_matrizes(catalogo, arquivos)
    for chunk in matrizes:
        chunk["texto_indexado"] = montar_texto_indexado(chunk, chunk["documento"])
        chunk["n_tokens"] = contar_tokens(chunk["texto"])
    todos += matrizes
    if matrizes:
        print(f"  matrizes curriculares: {len(matrizes)} trechos (um por módulo)")

    # Processando tudo: recria a coleção do zero (resultado reprodutível).
    # Processando só alguns: apaga apenas os chunks antigos desses arquivos.
    colecao = abrir_colecao(recriar=not args.arquivos)
    for arquivo in args.arquivos:
        colecao.delete(where={"arquivo": arquivo})

    print(f"Gerando embeddings de {len(todos)} chunks...")
    # O modelo e5 foi treinado com prefixos: "passage: " para os textos
    # guardados e "query: " para as perguntas. Sem isso, a busca piora.
    vetores = modelo.encode(["passage: " + c["texto_indexado"] for c in todos],
                            normalize_embeddings=True, batch_size=32,
                            show_progress_bar=True)

    campos_metadados = ["arquivo", "documento", "curso", "campus", "parte", "capitulo",
                        "secao", "artigo", "pagina", "pagina_fim", "n_tokens"]
    colecao.add(
        ids=[c["id"] for c in todos],
        embeddings=vetores.tolist(),
        documents=[c["texto_indexado"] for c in todos],
        metadatas=[{k: c[k] for k in campos_metadados} for c in todos],
    )
    print(f"Pronto: {colecao.count()} chunks no banco ({config.PASTA_CHROMA}).")


if __name__ == "__main__":
    main()
