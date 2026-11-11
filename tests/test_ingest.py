"""Limpeza dos PDFs e divisão em trechos (src/ingest.py), com linhas de exemplo."""

import ingest


def _linha(texto, pagina, zona="meio"):
    return {"texto": texto, "pagina": pagina, "zona": zona}


def test_cabecalho_repetido_e_numero_de_pagina_saem():
    linhas = []
    for p in range(1, 5):
        linhas += [_linha("Ministério da Educação", p, "topo"),
                   _linha(f"Art. {p}. Texto do artigo.", p),
                   _linha(f"Página {p} de 4", p, "fim")]
    restantes = [l["texto"] for l in ingest.remover_repetidos(linhas)]
    assert restantes == [f"Art. {p}. Texto do artigo." for p in range(1, 5)]


def test_assinatura_e_sumario_saem_e_o_anexo_e_marcado():
    linhas = [_linha("SUMÁRIO", 1), _linha("Seção I ........ 14", 1),
              _linha("Art. 1º Fica aprovado o PPC.", 2),
              _linha("PAULO BORGES DA CUNHA", 2), _linha("Presidente do CONSUP", 2),
              _linha("Documento assinado eletronicamente por Fulano", 2),
              _linha("1 APRESENTAÇÃO", 3)]
    restantes = ingest.remover_ruido(linhas)
    assert [l["texto"] for l in restantes] == ["Art. 1º Fica aprovado o PPC.", "1 APRESENTAÇÃO"]
    assert restantes[1].get("apos_assinatura") is True


def test_calendario_vira_um_trecho_por_campus():
    chunk = {"texto": "Calendário 2026\nCAMPUS: Teresina Central; 09/02; 22/12\n"
                      "CAMPUS: Angical; 02/03; 18/12", "pagina": 3}
    trechos = ingest.separar_linhas_da_tabela(chunk and [chunk], "CAMPUS:", "Semestres no campus:")
    assert trechos[0]["texto"] == "Calendário 2026"
    assert trechos[1]["texto"] == "Semestres no campus: Teresina Central; 09/02; 22/12"
    assert [t.get("campus") for t in trechos] == [None, "TERESINA CENTRAL", "ANGICAL"]


def test_normalizar_campus():
    assert ingest.normalizar_campus("São Raimundo Nonato ") == "SAO RAIMUNDO NONATO"


def test_trecho_longo_e_dividido_com_sobreposicao(monkeypatch):
    monkeypatch.setattr(ingest.config, "MAX_TOKENS_CHUNK", 10)
    monkeypatch.setattr(ingest.config, "SOBREPOSICAO_TOKENS", 4)
    contar = lambda texto: len(texto.split())  # noqa: E731 (uma "palavra" = um token)
    linhas = [_linha(f"linha {i} com quatro", 1) for i in range(6)]  # 4 tokens cada
    blocos = ingest.dividir_por_linhas(linhas, contar)
    assert len(blocos) > 1
    assert all(sum(contar(l["texto"]) for l in b) <= 10 for b in blocos)
    # A última linha de um bloco se repete no começo do seguinte
    assert blocos[1][0]["texto"] == blocos[0][-1]["texto"]
