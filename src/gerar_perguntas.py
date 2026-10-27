"""
Gera, para cada trecho das normas gerais, perguntas que um aluno faria e que
o trecho responde (técnica conhecida como doc2query).

O aluno escreve "largar a matéria"; a norma diz "cancelamento de disciplina".
A busca por embeddings não liga termos tão distantes. Com as perguntas
geradas a partir do próprio texto da norma, a ponte entre o vocabulário do
aluno e o da norma fica no banco: a ingestão indexa essas perguntas junto com
o trecho (ver ingest.py).

O resultado fica em data/processed/perguntas_sinteticas.json. Rodar de novo
só gera perguntas para os trechos novos ou alterados.

Uso:
    python src/ingest.py            # primeiro, para gerar os trechos
    python src/gerar_perguntas.py
    python src/ingest.py            # de novo, para indexar as perguntas
"""

import hashlib
import json
import re
import time

import config  # primeiro: ativa o modo offline do modelo, se já baixado

import ollama

PROMPT = """Você recebe um trecho de uma norma acadêmica do IFPI (Instituto Federal do Piauí).

Escreva 4 perguntas curtas que um aluno de graduação faria e que esse trecho responde.
Escreva como o aluno fala no dia a dia, com as palavras dele, e não com os termos \
técnicos da norma. Varie o jeito de perguntar.
Se o trecho não responde a nenhuma dúvida de aluno (por exemplo, só define objetivos \
da instituição ou deveres de professores), escreva apenas: NENHUMA

Escreva uma pergunta por linha, sem numeração e sem mais nada."""


def resumo(texto):
    return hashlib.sha1(texto.encode("utf-8")).hexdigest()[:12]


def gerar(texto, tentativas=5):
    try:
        resposta = ollama.chat(
            model=config.MODELO_LLM,
            messages=[{"role": "system", "content": PROMPT},
                      {"role": "user", "content": texto}],
            think=False, options={"temperature": 0, "num_predict": 200},
        )
    except Exception:  # o Ollama às vezes cai por falta de memória e reinicia sozinho
        if tentativas == 0:
            raise
        time.sleep(15)
        return gerar(texto, tentativas - 1)
    texto = re.sub(r"^.*?</think>", "", resposta.message.content, flags=re.DOTALL)
    linhas = [re.sub(r"^\s*(\d+[.)]|[-•*])\s*", "", l).strip() for l in texto.splitlines()]
    return [l for l in linhas if l.endswith("?")]


def main():
    saida = config.ARQUIVO_PERGUNTAS_SINTETICAS
    guardadas = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}

    trechos = []
    for arquivo in sorted(config.PASTA_PROCESSADOS.glob("*.json")):
        if arquivo == saida:
            continue
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        # Só as normas gerais: nos PPCs, a maior parte são ementas de disciplinas
        trechos += [c for c in dados["chunks"] if not c["curso"] and not c["fora_do_escopo"]]

    novas = 0
    for n, trecho in enumerate(trechos, start=1):
        chave = resumo(trecho["texto_indexado"])
        if guardadas.get(trecho["id"], {}).get("resumo") == chave:
            continue
        guardadas[trecho["id"]] = {"resumo": chave, "perguntas": gerar(trecho["texto_indexado"])}
        novas += 1
        print(f"{n}/{len(trechos)} {trecho['id']}: {guardadas[trecho['id']]['perguntas']}")
        if novas % 20 == 0:  # salva aos poucos, para poder continuar se parar
            saida.write_text(json.dumps(guardadas, ensure_ascii=False, indent=1), encoding="utf-8")

    # Remove os trechos que não existem mais
    ids = {t["id"] for t in trechos}
    guardadas = {k: v for k, v in guardadas.items() if k in ids}
    saida.write_text(json.dumps(guardadas, ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum(len(v["perguntas"]) for v in guardadas.values())
    print(f"Pronto: {novas} trechos processados agora; {total} perguntas para {len(guardadas)} trechos.")


if __name__ == "__main__":
    main()
