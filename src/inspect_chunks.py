"""
Mostra os chunks gerados pelo ingest.py, para conferir se a divisão por
artigo ficou correta. Lê os arquivos JSON de data/processed/.

Uso:
    python src/inspect_chunks.py                          # resumo de todos os documentos
    python src/inspect_chunks.py rn180_2023_tcc.pdf       # todos os chunks de um documento
    python src/inspect_chunks.py rn180_2023_tcc.pdf --artigo 12
    python src/inspect_chunks.py rn253_2025_od.pdf --busca trancamento
"""

import argparse
import json
from statistics import mean

import config


def carregar(arquivo):
    caminho = config.PASTA_PROCESSADOS / (arquivo.removesuffix(".pdf") + ".json")
    return json.loads(caminho.read_text(encoding="utf-8"))


def lacunas_na_numeracao(chunks):
    """Procura artigos 'pulados' (ex.: achou 11 e 13, mas não 12), por parte."""
    problemas = []
    for parte in dict.fromkeys(c["parte"] for c in chunks):
        numeros = sorted({int(c["artigo"].split("-")[0])
                          for c in chunks if c["artigo"] and c["parte"] == parte})
        if numeros:
            faltando = sorted(set(range(1, numeros[-1] + 1)) - set(numeros))
            if faltando:
                problemas.append(f"{parte}: faltam os artigos {faltando}")
    return problemas


def resumo():
    print(f"{'documento':30} {'chunks':>6} {'artigos':>7} {'s/ art.':>7} "
          f"{'tokens (mín/méd/máx)':>22}  avisos")
    for caminho in sorted(config.PASTA_PROCESSADOS.glob("*.json")):
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        chunks = dados["chunks"]
        tokens = [c["n_tokens"] for c in chunks]
        com_artigo = [c for c in chunks if c["artigo"]]
        avisos = lacunas_na_numeracao(chunks)
        if max(tokens) > config.MAX_TOKENS_CHUNK:
            avisos.append(f"chunk acima de {config.MAX_TOKENS_CHUNK} tokens")
        print(f"{dados['arquivo']:30} {len(chunks):>6} "
              f"{len({(c['parte'], c['artigo']) for c in com_artigo}):>7} "
              f"{len(chunks) - len(com_artigo):>7} "
              f"{min(tokens):>8}/{mean(tokens):>5.0f}/{max(tokens):>5}  "
              f"{'; '.join(avisos) or 'ok'}")


def mostrar(chunk):
    rotulo = f"Art. {chunk['artigo']}" if chunk["artigo"] else "(sem artigo)"
    paginas = (f"p. {chunk['pagina']}" if chunk["pagina"] == chunk["pagina_fim"]
               else f"p. {chunk['pagina']}-{chunk['pagina_fim']}")
    print("=" * 80)
    print(f"{chunk['id']} | {chunk['parte']} | {rotulo} | {paginas} | {chunk['n_tokens']} tokens")
    if chunk["capitulo"] or chunk["secao"]:
        print(f"contexto: {chunk['capitulo']}  {chunk['secao']}".rstrip())
    print("-" * 80)
    print(chunk["texto"])


def main():
    parser = argparse.ArgumentParser(description="Inspeciona os chunks gerados.")
    parser.add_argument("arquivo", nargs="?", help="PDF a inspecionar (sem isso: resumo)")
    parser.add_argument("--artigo", help="mostra só o artigo com esse número")
    parser.add_argument("--busca", help="mostra só chunks que contêm esse termo")
    args = parser.parse_args()

    if not args.arquivo:
        resumo()
        return

    chunks = carregar(args.arquivo)["chunks"]
    if args.artigo:
        chunks = [c for c in chunks if c["artigo"] == args.artigo]
    if args.busca:
        chunks = [c for c in chunks if args.busca.lower() in c["texto"].lower()]
    for chunk in chunks:
        mostrar(chunk)
    print(f"\n{len(chunks)} chunk(s) exibido(s).")


if __name__ == "__main__":
    main()
