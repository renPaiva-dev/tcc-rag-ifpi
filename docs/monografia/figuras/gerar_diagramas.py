"""
Gera os três diagramas da monografia (arquitetura, casos de uso e sequência)
como SVG e os converte em PNG com o Chrome (modo headless).

Uso: python docs/monografia/figuras/gerar_diagramas.py
"""

import subprocess
import tempfile
from pathlib import Path

PASTA = Path(__file__).resolve().parent
CHROME = "/usr/bin/google-chrome"

LINHA, FUNDO, TEXTO, SUAVE, DESTAQUE, DESTAQUE_FUNDO = (
    "#c9c7ba", "#ffffff", "#1f1e1b", "#5f5d55", "#2a6fdb", "#dbe6f4")
FAIXA = "#ececea"
FONTE = "Helvetica, Arial, 'Liberation Sans', sans-serif"


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Svg:
    def __init__(self, w, h, titulo):
        self.w, self.h, self.p = w, h, []
        self.texto(40, 42, titulo, 26, peso=700, ancora="start")

    def texto(self, x, y, t, tam=18, peso=400, cor=TEXTO, ancora="middle", estilo="normal"):
        self.p.append(f'<text x="{x}" y="{y}" font-size="{tam}" font-weight="{peso}" '
                      f'fill="{cor}" text-anchor="{ancora}" font-style="{estilo}">{esc(t)}</text>')

    def caixa(self, x, y, w, h, titulo, sub="", destaque=False, raio=16, tam=20):
        borda = DESTAQUE if destaque else LINHA
        fundo = DESTAQUE_FUNDO if destaque else FUNDO
        larg = 3 if destaque else 2
        self.p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{raio}" '
                      f'fill="{fundo}" stroke="{borda}" stroke-width="{larg}"/>')
        if sub:
            self.texto(x + w / 2, y + h / 2 - 4, titulo, tam, 700)
            self.texto(x + w / 2, y + h / 2 + 20, sub, 16, 400, SUAVE)
        else:
            self.texto(x + w / 2, y + h / 2 + 7, titulo, tam, 700)

    def faixa(self, x, y, w, h, titulo):
        self.p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="20" fill="{FAIXA}"/>')
        self.texto(x + 18, y + 34, titulo, 19, 700, SUAVE, "start")

    def losango(self, cx, cy, w, h, l1, l2=""):
        pts = f"{cx},{cy - h / 2} {cx + w / 2},{cy} {cx},{cy + h / 2} {cx - w / 2},{cy}"
        self.p.append(f'<polygon points="{pts}" fill="{FUNDO}" stroke="{LINHA}" stroke-width="2"/>')
        if l2:
            self.texto(cx, cy - 2, l1, 18)
            self.texto(cx, cy + 20, l2, 18)
        else:
            self.texto(cx, cy + 6, l1, 18)

    def seta(self, pontos, tracejada=False, rotulo=None, rx=0, ry=0):
        d = "M " + " L ".join(f"{x},{y}" for x, y in pontos)
        trac = ' stroke-dasharray="7 6"' if tracejada else ""
        self.p.append(f'<path d="{d}" fill="none" stroke="{LINHA}" stroke-width="2.4" '
                      f'marker-end="url(#ponta)"{trac}/>')
        if rotulo:
            self.texto(pontos[-1][0] + rx, pontos[-1][1] + ry, rotulo, 17, 400, SUAVE)

    def linha(self, x1, y1, x2, y2, tracejada=False, largura=2, cor=LINHA):
        trac = ' stroke-dasharray="7 6"' if tracejada else ""
        self.p.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{cor}" '
                      f'stroke-width="{largura}"{trac}/>')

    def bruto(self, trecho):
        self.p.append(trecho)

    def svg(self):
        defs = (f'<defs><marker id="ponta" markerWidth="10" markerHeight="10" refX="9" refY="5" '
                f'orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{LINHA}"/></marker></defs>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" font-family="{FONTE}">'
                f'<rect width="100%" height="100%" fill="#ffffff"/>{defs}{"".join(self.p)}</svg>')


def salvar(diagrama, nome):
    with tempfile.TemporaryDirectory() as pasta:
        arq = Path(pasta) / f"{nome}.svg"
        arq.write_text(diagrama.svg(), encoding="utf-8")
        destino = PASTA / f"{nome}.png"
        subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu",
                        "--hide-scrollbars", "--force-device-scale-factor=1",
                        f"--window-size={diagrama.w},{diagrama.h}",
                        f"--screenshot={destino}", f"file://{arq}"],
                       check=True, capture_output=True)
    print("ok", destino.name)


# --------------------------------------------------------------------------- arquitetura
def arquitetura():
    d = Svg(1340, 1180, "Só chega ao aluno uma resposta apoiada nas fontes; o resto vira recusa")
    # Ingestão
    d.faixa(28, 85, 1286, 185, "INGESTÃO (uma vez por versão dos documentos)")
    xs = [52, 371, 690, 1009]
    caixas = [("17 PDFs oficiais", "+ catálogo de cursos"), ("Extração e limpeza", "ligaduras, tabelas, rodapés"),
              ("Trechos", "por artigo; curso nos PPCs"), ("Embeddings", "multilingual-e5-small")]
    for x, (t, s) in zip(xs, caixas):
        d.caixa(x, 130, 266, 86, t, s)
    for x in xs[:3]:
        d.seta([(x + 266, 173), (x + 319, 173)])
    d.caixa(1009, 300, 266, 86, "ChromaDB", "1.815 trechos")
    d.seta([(1142, 216), (1142, 300)])

    # Consulta
    d.faixa(28, 420, 1286, 740, "CONSULTA (a cada pergunta)")
    # Entradas do aluno
    d.caixa(52, 470, 266, 86, "Pergunta", "+ curso escolhido")
    d.caixa(371, 470, 266, 86, "Memória de conversa", "reescreve o seguimento")
    d.caixa(690, 470, 266, 86, "Busca vetorial", "20 gerais + 10 do PPC")
    d.caixa(1009, 470, 266, 86, "Reranker", "fica 4 + 2 trechos")
    d.seta([(318, 513), (371, 513)])
    d.seta([(637, 513), (690, 513)])
    d.seta([(956, 513), (1009, 513)])
    d.seta([(1142, 386), (1142, 440), (823, 440), (823, 470)])

    # Similaridade
    d.seta([(1142, 556), (1142, 595)])
    d.losango(1142, 660, 300, 130, "Similaridade", "≥ limiar?")
    d.texto(985, 704, "0,85 local · 0,82 API", 15, 400, SUAVE, "end")

    # SUAP (dados da sessão do login)
    d.caixa(52, 610, 266, 96, "SUAP do aluno", "dados da sessão (login)")
    d.caixa(371, 610, 266, 96, "Contas em código", "faltas, notas, horários")
    d.seta([(318, 658), (371, 658)])
    d.seta([(504, 706), (504, 752), (1230, 752), (1230, 790)], tracejada=True)

    # Modelo de linguagem e verificação
    d.caixa(1009, 790, 266, 96, "Modelo de linguagem", "Qwen3 4B local ou API")
    d.seta([(1142, 725), (1142, 790)], rotulo="sim", rx=26, ry=-14)
    d.losango(823, 838, 250, 120, "Disse que", "não sabe?")
    d.seta([(1009, 838), (948, 838)])
    d.caixa(371, 790, 266, 96, "Resposta", "com citações", destaque=True)
    d.seta([(698, 838), (637, 838)], rotulo="não", rx=30, ry=-12)
    d.caixa(1009, 980, 266, 96, "Recusa fixa", "orienta a Coordenação")
    d.seta([(823, 898), (823, 1028), (1009, 1028)])
    d.texto(845, 940, "sim", 17, 400, SUAVE, "start")
    d.seta([(1292, 660), (1300, 660), (1300, 1028), (1275, 1028)])
    d.texto(1288, 690, "não", 17, 400, SUAVE, "end")
    d.texto(40, 1150, "Linha tracejada: os dados do SUAP vão ao prompt só quando a pergunta é sobre a situação do aluno.",
            15, 400, SUAVE, "start", "italic")
    salvar(d, "arquitetura")


# --------------------------------------------------------------------------- casos de uso
def casos_de_uso():
    d = Svg(1340, 940, "O aluno conversa e consulta o SUAP; indexação e avaliação ficam com o mantenedor")
    d.bruto(f'<rect x="265" y="110" width="815" height="790" rx="18" fill="none" stroke="{LINHA}" stroke-width="2.4"/>')
    d.texto(294, 148, "Assistente Acadêmico IFPI", 19, 700, SUAVE, "start")

    def caso(cx, cy, t, destaque=False, w=370):
        borda = DESTAQUE if destaque else LINHA
        fundo = DESTAQUE_FUNDO if destaque else FUNDO
        d.bruto(f'<ellipse cx="{cx}" cy="{cy}" rx="{w / 2}" ry="40" fill="{fundo}" '
                f'stroke="{borda}" stroke-width="{3 if destaque else 2}"/>')
        d.texto(cx, cy + 6, t, 18, 700 if destaque else 400)

    def ator(cx, cy, nome):
        d.bruto(f'<circle cx="{cx}" cy="{cy - 52}" r="17" fill="none" stroke="{LINHA}" stroke-width="3"/>')
        d.linha(cx, cy - 35, cx, cy + 18, largura=3)
        d.linha(cx - 28, cy - 14, cx + 28, cy - 14, largura=3)
        d.linha(cx, cy + 18, cx - 24, cy + 58, largura=3)
        d.linha(cx, cy + 18, cx + 24, cy + 58, largura=3)
        d.texto(cx, cy + 92, nome, 20, 700)

    esq = [("Fazer pergunta", True), ("Usar pergunta sugerida", False), ("Escolher curso", False),
           ("Ver fontes e trechos", False), ("Entrar com o SUAP (ou demonstração)", False),
           ("Perguntar sobre a minha situação", False), ("Fazer pergunta de seguimento", False),
           ("Iniciar nova conversa", False)]
    ys = [225 + i * 88 for i in range(len(esq))]
    for (t, dest), y in zip(esq, ys):
        caso(480, y, t, dest, 380)
    dir_ = ["Indexar documentos", "Calibrar limiar", "Escolher modelo e reranker",
            "Avaliar com os gabaritos", "Comparar sem RAG"]
    ysd = [225 + i * 88 for i in range(len(dir_))]
    for t, y in zip(dir_, ysd):
        caso(880, y, t, False, 330)

    ator(130, 520, "Aluno")
    ator(1215, 450, "Mantenedor")
    for y in ys:
        d.linha(158, 520, 290, y, cor=LINHA, largura=1.6)
    for y in ysd:
        d.linha(1187, 450, 1045, y, cor=LINHA, largura=1.6)
    # «inclui»
    d.seta([(520, ys[1] - 40), (520, ys[0] + 40)], tracejada=True)
    d.bruto(f'<text x="540" y="274" font-size="15" fill="{SUAVE}" stroke="#ffffff" stroke-width="5" paint-order="stroke" text-anchor="start">«inclui»</text>')
    # SUAP (sistema externo)
    d.bruto(f'<rect x="1135" y="685" width="170" height="70" rx="14" fill="{FUNDO}" stroke="{LINHA}" stroke-width="2.4"/>')
    d.texto(1220, 716, "SUAP", 20, 700)
    d.texto(1220, 740, "(sistema externo)", 15, 400, SUAVE)
    d.seta([(1135, 720), (668, ys[4])], tracejada=True)
    d.seta([(1135, 730), (668, ys[5])], tracejada=True)
    salvar(d, "casos_de_uso")


# --------------------------------------------------------------------------- sequência
def sequencia():
    d = Svg(1480, 1340, "Memória, busca e limiar acontecem antes de o modelo ser chamado")
    atores = ["Aluno", "Interface", "answer.py", "llm.py", "retrieve.py", "ChromaDB", "Reranker", "SUAP", "Modelo"]
    x0, dx = 100, 160
    xs = {a: x0 + i * dx for i, a in enumerate(atores)}
    for a, x in xs.items():
        d.bruto(f'<rect x="{x - 66}" y="72" width="132" height="58" rx="14" fill="{FUNDO}" stroke="{LINHA}" stroke-width="2"/>')
        d.texto(x, 108, a, 18, 700)
        d.linha(x, 130, x, 1310, tracejada=True, largura=1.6)
    y = [150]

    def msg(de, para, t, tracejada=False, passo=52):
        y[0] += passo
        a, b = xs[de], xs[para]
        d.seta([(a, y[0]), (b - (8 if b > a else -8), y[0])], tracejada=tracejada)
        d.texto((a + b) / 2, y[0] - 9, t, 16)

    msg("Aluno", "Interface", "login no SUAP (uma vez)", passo=48)
    msg("Interface", "SUAP", "matrícula e senha", passo=44)
    msg("SUAP", "Interface", "dados do aluno (ficam só na sessão)", True, 44)
    msg("Aluno", "Interface", "pergunta + curso", passo=56)
    msg("Interface", "answer.py", "responder(pergunta, aluno, anteriores)")
    msg("answer.py", "llm.py", "pergunta_completa()", passo=48)
    msg("llm.py", "Modelo", "reescreve o seguimento", passo=48)
    msg("llm.py", "answer.py", "pergunta completa", True, 48)
    msg("answer.py", "retrieve.py", "buscar()")
    msg("retrieve.py", "ChromaDB", "20 gerais + 10 do PPC", passo=48)
    msg("ChromaDB", "retrieve.py", "candidatos", True, 48)
    msg("retrieve.py", "Reranker", "reordenar", passo=48)
    msg("Reranker", "retrieve.py", "4 + 2 trechos", True, 48)
    msg("retrieve.py", "answer.py", "trechos", True, 48)
    topo = y[0] + 34
    d.bruto(f'<rect x="{xs["Interface"] - 40}" y="{topo}" width="{xs["Modelo"] - xs["Interface"] + 90}" height="238" rx="14" '
            f'fill="#f3f3f1" stroke="{LINHA}" stroke-width="2"/>')
    d.texto(xs["Modelo"] + 40, topo + 28, "[maior similaridade ≥ limiar]", 17, 700, SUAVE, "end")
    y[0] = topo + 34
    msg("answer.py", "Modelo", "prompt com regras + trechos rotulados + dados da sessão, se a pergunta pede", passo=34)
    msg("Modelo", "Interface", "resposta aos poucos (streaming)", True, 52)
    d.linha(xs["Interface"] - 40, y[0] + 28, xs["Modelo"] + 50, y[0] + 28, tracejada=True)
    d.texto(xs["Modelo"] + 40, y[0] + 52, "[senão]", 17, 700, SUAVE, "end")
    msg("answer.py", "Interface", "recusa fixa", True, 70)
    y[0] += 40
    msg("answer.py", "Interface", "resposta + fontes + pergunta completa", True, 64)
    msg("Interface", "Aluno", "citações numeradas e «Entendi como…»", True, 52)
    salvar(d, "sequencia")


if __name__ == "__main__":
    arquitetura()
    casos_de_uso()
    sequencia()
