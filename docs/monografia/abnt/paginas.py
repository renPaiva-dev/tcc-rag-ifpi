"""Lê o PDF da passagem anterior e descobre a página impressa de cada título, figura e tabela."""
import json
import re
import sys

import pymupdf

pdf, mapa_arq, saida = sys.argv[1:4]
mapa = json.load(open(mapa_arq))
paginas = [re.sub(r"\s+", " ", p.get_text()) for p in pymupdf.open(pdf)]

# A página impressa conta a partir da folha de rosto (a capa não conta): índice 0-based = número
inicio = next(i for i, t in enumerate(paginas) if i > 5 and re.search(r"(^|\s)1 INTRODUÇÃO", t) and "SUMÁRIO" not in t)
resultado = {"inicio_numeracao": inicio, "total_folhas": len(paginas) - 1}


def procurar(itens, desde):
    pos = desde
    for item in itens:
        alvo = re.sub(r"\s+", " ", item["texto"]).strip()
        achou = None
        for i in range(pos, len(paginas)):
            if alvo in paginas[i]:
                achou = i
                break
        if achou is None:
            print("NÃO ACHEI:", alvo)
            continue
        resultado[item["chave"]] = achou
        pos = achou


procurar(mapa["secoes"], inicio)
procurar(mapa["figuras"], inicio)
procurar(mapa["tabelas"], inicio)
json.dump(resultado, open(saida, "w"), indent=1)
print("início da numeração (página impressa):", inicio, "| folhas:", resultado["total_folhas"])
