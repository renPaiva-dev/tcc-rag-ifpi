"""
Gera os diagramas da monografia no estilo do diagrama de arquitetura feito no
diagrams.net (fundo escuro quadriculado, caixas de borda clara e cantos
arredondados, setas finas): casos de uso, sequência, componentes e classes.

A arquitetura é a imagem feita no diagrams.net (arquitetura_drawio.png); aqui
ela só é recortada e perde a linha tracejada de quebra de página do editor.

Uso: python docs/monografia/figuras/gerar_diagramas.py
"""

import math
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

PASTA = Path(__file__).resolve().parent
CHROME = "/usr/bin/google-chrome"
ESCALA = 2  # PNG com o dobro da resolução, para a impressão

FUNDO, GRADE_FINA, GRADE_GROSSA = "#161616", "#1a1a1a", "#2c2c2c"
CAIXA, BORDA, TEXTO, SUAVE = "#121212", "#e6e6e6", "#f2f2f2", "#a8a8a8"
FONTE = "Helvetica, Arial, 'Liberation Sans', sans-serif"


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Svg:
    def __init__(self, w, h):
        self.w, self.h, self.p = w, h, []

    def texto(self, x, y, t, tam=11, cor=TEXTO, ancora="middle", peso=400, estilo="normal"):
        self.p.append(f'<text x="{x}" y="{y}" font-size="{tam}" font-weight="{peso}" '
                      f'fill="{cor}" text-anchor="{ancora}" font-style="{estilo}">{esc(t)}</text>')

    def linhas_centradas(self, cx, cy, linhas, tam=11, cor=TEXTO, peso=400):
        topo = cy - (len(linhas) - 1) * (tam + 3) / 2 + tam * 0.35
        for i, t in enumerate(linhas):
            self.texto(cx, topo + i * (tam + 3), t, tam, cor, peso=peso)

    def caixa(self, x, y, w, h, titulo, sub=""):
        self.p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{CAIXA}" '
                      f'stroke="{BORDA}" stroke-width="1"/>')
        if sub:
            self.texto(x + w / 2, y + h / 2 - 2, titulo, 11)
            self.texto(x + w / 2, y + h / 2 + 13, sub, 9.5, SUAVE)
        else:
            self.linhas_centradas(x + w / 2, y + h / 2, titulo.split("\n"))

    def moldura(self, x, y, w, h, rotulo, tracejada=True):
        trac = ' stroke-dasharray="5 4"' if tracejada else ""
        self.p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="none" '
                      f'stroke="{SUAVE}" stroke-width="1"{trac}/>')
        self.texto(x + 12, y + 20, rotulo, 12, ancora="start")

    def elipse(self, cx, cy, rx, ry, t):
        self.p.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{CAIXA}" '
                      f'stroke="{BORDA}" stroke-width="1"/>')
        self.linhas_centradas(cx, cy, t.split("\n"), 11)

    def linha(self, pontos, tracejada=False, ponta=None, cor=BORDA):
        """ponta: None (associação), "cheia" (chamada) ou "aberta" (dependência/retorno)."""
        d = "M " + " L ".join(f"{x},{y}" for x, y in pontos)
        trac = ' stroke-dasharray="5 4"' if tracejada else ""
        marca = f' marker-end="url(#{ponta})"' if ponta else ""
        self.p.append(f'<path d="{d}" fill="none" stroke="{cor}" stroke-width="1"{trac}{marca}/>')

    def bruto(self, trecho):
        self.p.append(trecho)

    def svg(self):
        defs = (
            f'<defs>'
            f'<pattern id="fina" width="7" height="7" patternUnits="userSpaceOnUse">'
            f'<path d="M7,0 L0,0 0,7" fill="none" stroke="{GRADE_FINA}" stroke-width="1"/></pattern>'
            f'<pattern id="grade" width="28" height="28" patternUnits="userSpaceOnUse">'
            f'<rect width="28" height="28" fill="url(#fina)"/>'
            f'<path d="M28,0 L0,0 0,28" fill="none" stroke="{GRADE_GROSSA}" stroke-width="1"/></pattern>'
            f'<marker id="cheia" markerWidth="8" markerHeight="8" refX="7.5" refY="4" orient="auto" '
            f'markerUnits="userSpaceOnUse"><path d="M0,0.5 L8,4 L0,7.5 z" fill="{BORDA}"/></marker>'
            f'<marker id="aberta" markerWidth="10" markerHeight="10" refX="9" refY="5" orient="auto" '
            f'markerUnits="userSpaceOnUse"><path d="M0,0.5 L9,5 L0,9.5" fill="none" '
            f'stroke="{BORDA}" stroke-width="1"/></marker>'
            f'</defs>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" font-family="{FONTE}">{defs}'
                f'<rect width="100%" height="100%" fill="{FUNDO}"/>'
                f'<rect width="100%" height="100%" fill="url(#grade)"/>{"".join(self.p)}</svg>')


def salvar(diagrama, nome):
    with tempfile.TemporaryDirectory() as pasta:
        arq = Path(pasta) / f"{nome}.svg"
        arq.write_text(diagrama.svg(), encoding="utf-8")
        destino = PASTA / f"{nome}.png"
        subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu",
                        "--hide-scrollbars", f"--force-device-scale-factor={ESCALA}",
                        f"--window-size={diagrama.w},{diagrama.h}",
                        f"--screenshot={destino}", f"file://{arq}"],
                       check=True, capture_output=True)
    print("ok", destino.name)


def borda_elipse(cx, cy, rx, ry, x, y):
    """Ponto da borda da elipse na direção de (x, y)."""
    a = math.atan2((y - cy) / ry, (x - cx) / rx)
    return cx + rx * math.cos(a), cy + ry * math.sin(a)


# --------------------------------------------------------------------------- arquitetura
def arquitetura():
    """Recorta a imagem do diagrams.net e apaga a quebra de página do editor (x = 601)."""
    im = Image.open(PASTA / "arquitetura_drawio.png").convert("RGB")
    px = im.load()
    for y in range(im.height):
        # só onde a linha passa no fundo; onde cruza texto ou borda, fica como está
        if max(px[600, y]) < 60 and max(px[602, y]) < 60:
            px[601, y] = px[600, y]
    im.crop((78, 56, 706, 616)).save(PASTA / "arquitetura.png")
    print("ok arquitetura.png")


# --------------------------------------------------------------------------- casos de uso
def casos_de_uso():
    d = Svg(860, 600)
    d.moldura(180, 16, 664, 568, "ASSISTENTE ACADÊMICO IFPI", tracejada=False)

    # Ator
    ax, ay = 78, 280
    d.bruto(f'<circle cx="{ax}" cy="{ay - 40}" r="11" fill="none" stroke="{BORDA}"/>')
    d.linha([(ax, ay - 29), (ax, ay + 6)])
    d.linha([(ax - 20, ay - 16), (ax + 20, ay - 16)])
    d.linha([(ax, ay + 6), (ax - 16, ay + 32)])
    d.linha([(ax, ay + 6), (ax + 16, ay + 32)])
    d.texto(ax, ay + 52, "ALUNO", 12)

    rx, ry = 118, 25
    esquerda = {
        "curso": (330, 70, "Escolher curso"),
        "suap": (330, 155, "Entrar com o SUAP\n(ou aluno de demonstração)"),
        "pergunta": (330, 280, "Fazer pergunta"),
        "fontes": (330, 375, "Ver fontes e trechos"),
        "nova": (330, 455, "Iniciar nova conversa"),
        "sem_rag": (330, 535, "Comparar com a\nresposta sem RAG"),
    }
    for cx, cy, t in esquerda.values():
        d.elipse(cx, cy, rx, ry, t)
        d.linha([(ax + 22, ay - 8), (cx - rx, cy)])

    direita = {
        "sugerida": (680, 95, "Usar pergunta sugerida", "extend"),
        "seguimento": (680, 185, "Fazer pergunta\nde seguimento", "extend"),
        "situacao": (680, 280, "Perguntar sobre a\nminha situação", "extend"),
        "busca": (680, 395, "Buscar nas normas\ne no PPC do curso", "include"),
    }
    pcx, pcy, _ = esquerda["pergunta"]
    for cx, cy, t, tipo in direita.values():
        d.elipse(cx, cy, 130, ry, t)
        ponto_dir = borda_elipse(cx, cy, 130, ry, pcx, pcy)
        ponto_perg = borda_elipse(pcx, pcy, rx, ry, cx, cy)
        # «extend»: do caso que estende para o caso base; «include»: do base para o incluído
        pontos = [ponto_dir, ponto_perg] if tipo == "extend" else [ponto_perg, ponto_dir]
        d.linha(pontos, tracejada=True, ponta="aberta")
        mx, my = (ponto_dir[0] + ponto_perg[0]) / 2, (ponto_dir[1] + ponto_perg[1]) / 2
        d.bruto(f'<rect x="{mx - 26}" y="{my - 8}" width="52" height="14" fill="{FUNDO}"/>')
        d.texto(mx, my + 3, f"«{tipo}»", 10, SUAVE)
    sx, sy, _, _ = direita["situacao"]
    d.texto(sx, sy + 40, "condição: aluno conectado ao SUAP", 9.5, SUAVE, estilo="italic")
    salvar(d, "casos_de_uso")


# --------------------------------------------------------------------------- sequência
def sequencia():
    nomes = ["ALUNO", "INTERFACE\napp.py", "answer.py", "llm.py", "MODELO\nQwen3 / API",
             "retrieve.py", "CHROMADB", "RERANKER", "suap.py", "API DO SUAP"]
    passo_x, x0 = 96, 56
    xs = {n.split("\n")[0]: x0 + i * passo_x for i, n in enumerate(nomes)}
    A, I, R, L, M = xs["ALUNO"], xs["INTERFACE"], xs["answer.py"], xs["llm.py"], xs["MODELO"]
    B, C, K, S, P = xs["retrieve.py"], xs["CHROMADB"], xs["RERANKER"], xs["suap.py"], xs["API DO SUAP"]
    w = x0 * 2 + passo_x * (len(nomes) - 1)
    d = Svg(w, 1060)
    fim = 1045
    for n in nomes:
        x = xs[n.split("\n")[0]]
        d.linha([(x, 54), (x, fim)], tracejada=True, cor="#6a6a6a")
        d.caixa(x - 44, 14, 88, 40, n)

    y = [78]

    def msg(de, para, t, retorno=False, passo=26):
        yy = y[0]
        if de == para:  # mensagem para si mesmo
            d.linha([(de, yy), (de + 26, yy), (de + 26, yy + 12), (de + 3, yy + 12)], ponta="cheia")
            d.texto(de + 32, yy + 9, t, 9.5, ancora="start")
            y[0] += passo + 8
            return
        fim_x = para - 3 if para > de else para + 3
        d.linha([(de, yy), (fim_x, yy)], tracejada=retorno, ponta="aberta" if retorno else "cheia")
        d.texto((de + para) / 2, yy - 5, t, 9.5)
        y[0] += passo

    def fragmento(x1, x2, y_ini, y_fim, op, guarda):
        d.bruto(f'<rect x="{x1}" y="{y_ini}" width="{x2 - x1}" height="{y_fim - y_ini}" fill="none" '
                f'stroke="{SUAVE}" stroke-width="1"/>')
        d.bruto(f'<path d="M{x1},{y_ini + 16} L{x1 + 30},{y_ini + 16} L{x1 + 36},{y_ini + 10} '
                f'L{x1 + 36},{y_ini}" fill="none" stroke="{SUAVE}" stroke-width="1"/>')
        d.texto(x1 + 5, y_ini + 12, op, 10, ancora="start", peso=700)
        d.texto(x1 + 42, y_ini + 12, guarda, 9.5, SUAVE, ancora="start")

    # Login (uma vez por sessão)
    ini = y[0]
    y[0] += 26
    msg(A, I, "matrícula e senha")
    msg(I, S, "entrar(); carregar_aluno()")
    msg(S, P, "token; dados, turmas, avaliações")
    msg(P, S, "JSON", retorno=True)
    msg(S, I, "aluno (fica só na sessão)", retorno=True)
    fragmento(A - 40, P + 46, ini - 10, y[0] - 12, "opt", "[o aluno entra com o SUAP, uma vez]")

    y[0] += 6
    msg(A, I, "pergunta + curso")
    msg(I, R, "responder(pergunta, curso, aluno, anteriores)")
    msg(R, L, "pergunta_completa()")
    ini = y[0]
    y[0] += 26
    msg(L, M, "reescreve o seguimento")
    msg(M, L, "pergunta que se entende sozinha", retorno=True)
    fragmento(L - 40, M + 50, ini - 10, y[0] - 12, "opt", "[há conversa anterior]")
    msg(L, R, "pergunta completa", retorno=True)
    msg(R, B, "buscar(pergunta, curso)")
    msg(B, C, "20 gerais + 10 do PPC")
    msg(C, B, "candidatos", retorno=True)
    msg(B, K, "reordenar")
    msg(K, B, "4 + 2 trechos", retorno=True)
    msg(B, R, "trechos e similaridade", retorno=True)

    ini = y[0]
    y[0] += 26
    msg(R, B, "trechos_dos_artigos() (regras usadas nas contas)")
    msg(B, R, "artigos", retorno=True)
    msg(R, S, "resumo(aluno, pergunta)")
    msg(S, R, "situação do aluno (sem chamar o SUAP)", retorno=True)
    fragmento(R - 40, S + 46, ini - 10, y[0] - 12, "opt", "[pergunta sobre a situação do aluno]")

    ini = y[0]
    y[0] += 26
    msg(R, L, "chamar_llm(prompt, trechos, situação)")
    msg(L, M, "prompt")
    msg(M, L, "texto aos poucos", retorno=True)
    msg(L, I, "ao_receber(texto parcial)", retorno=True)
    msg(L, R, "resposta", retorno=True)
    msg(R, R, "se veio a frase de recusa: recusa fixa")
    meio = y[0] - 4
    y[0] += 22
    msg(R, R, "recusa fixa, sem chamar o modelo")
    fragmento(A + 20, S + 46, ini - 10, y[0] - 12, "alt",
              "[maior similaridade ≥ limiar, ou pergunta pessoal]")
    d.linha([(A + 20, meio), (S + 46, meio)], tracejada=True, cor=SUAVE)
    d.texto(A + 26, meio + 13, "[senão]", 9.5, SUAVE, ancora="start")

    y[0] += 4
    msg(R, R, "registrar(resultado) (log sem dados do SUAP)")
    msg(R, I, "resultado", retorno=True)
    msg(I, A, "resposta com citações e fontes", retorno=True)
    salvar(d, "sequencia")


# --------------------------------------------------------------------------- componentes
def componentes():
    d = Svg(900, 720)
    c = [30, 240, 450, 690]
    lin = {"A": 60, "B": 170, "C": 280, "D": 390, "E": 500, "F": 610}
    W, H = 180, 56
    d.moldura(14, 26, 640, 662, "MÁQUINA LOCAL (notebook com GPU de 6 GB)")
    d.moldura(672, 26, 214, 662, "INTERNET")

    def cx(col):
        return c[col] + W / 2

    caixas = [
        (1, "A", "INTERFACE", "app.py · Streamlit"),
        (0, "B", "AVALIAÇÃO E TESTES", "eval/ · tests/"),
        (1, "B", "NÚCLEO DA RESPOSTA", "answer.py"),
        (2, "B", "DADOS DO ALUNO", "suap.py · contas em código"),
        (3, "B", "API DO SUAP", "suap.ifpi.edu.br/api"),
        (0, "C", "BUSCA", "retrieve.py"),
        (1, "C", "MODELO DE LINGUAGEM", "llm.py · memória de conversa"),
        (2, "C", "LOG DAS INTERAÇÕES", "logs/interacoes.jsonl"),
        (0, "D", "CHROMADB", "chroma_db/ · 1.815 trechos"),
        (1, "D", "OLLAMA", "Qwen3 4B (padrão)"),
        (3, "D", "API DE IA (opcional)", "Groq · gpt-oss-120b"),
        (0, "E", "INGESTÃO (uma vez)", "ingest.py"),
        (1, "E", "EMBEDDINGS E RERANKER", "modelos/ · e5-small, bge"),
        (0, "F", "PDFS OFICIAIS + CATÁLOGO", "data/"),
    ]
    for col, l, t, s in caixas:
        d.caixa(c[col], lin[l], W, H, t, s)

    A, B, C, D, E, F = (lin[k] for k in "ABCDEF")
    seta = lambda pts, **kw: d.linha(pts, ponta="cheia", **kw)
    seta([(cx(1), A + H), (cx(1), B)])                                   # interface → núcleo
    seta([(c[1] + W, A + 28), (cx(2), A + 28), (cx(2), B)])               # interface → suap (login)
    d.texto(cx(2) + 6, A + 22, "entrar()", 9.5, SUAVE, ancora="start")
    seta([(c[0] + W, B + 28), (c[1], B + 28)])                            # avaliação → núcleo
    seta([(c[1] + W, B + 28), (c[2], B + 28)])                            # núcleo → suap (resumo)
    seta([(cx(1), B + H), (cx(1), C)])                                   # núcleo → llm
    seta([(c[1] + 30, B + H), (c[1] + 30, C - 26), (cx(0), C - 26), (cx(0), C)])   # núcleo → busca
    seta([(c[1] + W - 30, B + H), (c[1] + W - 30, C - 26), (cx(2), C - 26), (cx(2), C)])  # → log
    d.linha([(c[2] + W, B + 28), (c[3], B + 28)], tracejada=True, ponta="cheia")  # suap → API
    seta([(cx(0), C + H), (cx(0), D)])                                   # busca → chroma
    seta([(c[0] + W, C + 20), (225, C + 20), (225, E + 16), (c[1], E + 16)])  # busca → modelos
    seta([(cx(1), C + H), (cx(1), D)])                                   # llm → ollama
    d.linha([(c[1] + W, C + 40), (435, C + 40), (435, D + 28), (c[3], D + 28)],
            tracejada=True, ponta="cheia")                               # llm → API de IA
    seta([(cx(0), E), (cx(0), D + H)])                                   # ingestão → chroma
    seta([(c[0] + W, E + 40), (c[1], E + 40)])                            # ingestão → modelos
    seta([(cx(0), E + H), (cx(0), F)])                                   # ingestão → pdfs
    d.texto(30, 708, "Tracejado: só com LLM_PROVEDOR=api (IA) e com o aluno conectado (SUAP).",
            10, SUAVE, ancora="start", estilo="italic")
    salvar(d, "componentes")


# --------------------------------------------------------------------------- classes
def classes():
    d = Svg(1000, 720)
    h_tit, h_lin = 34, 17

    def classe(x, y, w, estereotipo, nome, atributos, metodos):
        h = h_tit + 10 + h_lin * len(atributos) + 10 + h_lin * len(metodos) + 6
        d.bruto(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{CAIXA}" '
                f'stroke="{BORDA}" stroke-width="1"/>')
        d.texto(x + w / 2, y + 13, f"«{estereotipo}»", 9, SUAVE)
        d.texto(x + w / 2, y + 27, nome, 12, peso=700)
        yy = y + h_tit
        d.linha([(x, yy), (x + w, yy)])
        yy += 4
        for a in atributos:
            yy += h_lin
            d.texto(x + 10, yy - 4, a, 10, ancora="start")
        yy += 6
        d.linha([(x, yy), (x + w, yy)])
        yy += 2
        for m in metodos:
            yy += h_lin
            d.texto(x + 10, yy - 4, m, 10, ancora="start")
        return x, y, w, h

    app = classe(20, 30, 280, "módulo", "app",
                 ["session_state: historico, aluno"],
                 ["conectar_suap()", "mostrar_resposta(resultado, n)",
                  "mostrar_fontes(resultado, citacoes)"])
    ans = classe(350, 30, 330, "módulo", "answer",
                 ["FRASE_RECUSA", "PROMPT_RAG, PROMPT_RAG_ALUNO"],
                 ["responder(pergunta, curso, aluno, anteriores): Resultado",
                  "responder_sem_rag(pergunta): Resultado",
                  "corrigir_rotulos(resposta, trechos)", "registrar(resultado)"])
    llm = classe(730, 30, 250, "módulo", "llm",
                 ["PROMPT_SEGUIMENTO"],
                 ["chamar_llm(prompt_sistema, mensagem,", "    ao_receber, modelo): str",
                  "pergunta_completa(pergunta,", "    anteriores, disciplinas): str"])
    ing = classe(20, 290, 280, "módulo", "ingest",
                 ["RE_ARTIGO, RE_ANEXO"],
                 ["extrair_paginas(caminho_pdf)", "segmentar(linhas, contar_tokens)",
                  "processar_documento(arquivo, linhas, ...)"])
    ret = classe(350, 290, 280, "módulo", "retrieve",
                 ["usa config: CANDIDATOS, TOP_K, TOP_K_PPC"],
                 ["buscar(pergunta, k, curso): Trecho[]", "trechos_dos_artigos(arquivo, artigos)",
                  "reordenar(reranker, versoes, trechos)", "rotulo_citacao(trecho): str"])
    sp = classe(730, 290, 250, "módulo", "suap",
                ["PERFIS_DEMO", "FREQUENCIA_MINIMA, MEDIA_APROVACAO"],
                ["entrar(usuario, senha): token", "carregar_aluno(token): Aluno",
                 "pergunta_pessoal(pergunta, aluno)", "resumo(aluno, pergunta): str",
                 "analisar(disciplina)", "previsao_conclusao(aluno)"])
    tr = classe(20, 560, 280, "dicionário", "Trecho",
                ["id, texto, documento, arquivo", "artigo, pagina, curso, campus",
                 "similaridade, relevancia, citacao"], [])
    rs = classe(350, 560, 330, "dicionário", "Resultado",
                ["pergunta, pergunta_completa, curso, modo", "modelo, resposta, recusou, motivo_recusa",
                 "fontes, citacoes, tempo_ms, usou_suap"], [])
    al = classe(730, 560, 250, "dicionário", "Aluno",
                ["nome, curso, periodo, ira", "disciplinas, historico, requisitos",
                 "avaliacoes, turmas"], [])

    def fundo(c):
        return c[1] + c[3]

    usa = lambda pts, rot="«usa»", rx=0, ry=-5: (
        d.linha(pts, tracejada=True, ponta="aberta"),
        d.texto((pts[-2][0] + pts[-1][0]) / 2 + rx, (pts[-2][1] + pts[-1][1]) / 2 + ry, rot, 9.5, SUAVE))
    usa([(300, 70), (350, 70)])                                        # app → answer
    usa([(680, 70), (730, 70)])                                        # answer → llm
    usa([(490, fundo(ans)), (490, 290)], rx=26, ry=0)                   # answer → retrieve
    usa([(680, fundo(ans) - 10), (855, fundo(ans) - 10), (855, 290)], rx=24, ry=0)  # answer → suap
    usa([(160, 30), (160, 14), (990, 14), (990, 320), (980, 320)], rx=-15, ry=-80)  # app → suap
    cria = "«cria»"
    usa([(160, fundo(ing)), (160, 560)], cria, rx=24, ry=0)            # ingest → Trecho
    usa([(400, fundo(ret)), (400, 535), (240, 535), (240, 560)], cria, rx=80, ry=-20)  # retrieve → Trecho
    usa([(665, fundo(ans)), (665, 560)], cria, rx=-28, ry=150)          # answer → Resultado
    usa([(855, fundo(sp)), (855, 560)], cria, rx=24, ry=0)             # suap → Aluno
    d.texto(20, 708, "Seta tracejada: dependência («usa» chama funções; «cria» monta o dicionário). "
            "app → suap: login.", 10, SUAVE, ancora="start", estilo="italic")
    salvar(d, "classes")


if __name__ == "__main__":
    arquitetura()
    casos_de_uso()
    sequencia()
    componentes()
    classes()
