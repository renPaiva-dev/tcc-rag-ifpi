"""
Citações: extração dos rótulos, correção dos rótulos copiados errado pela IA
e limpeza dos caracteres que faziam o sistema perder a fonte.
"""

import answer
import llm
from retrieve import rotulo_citacao

ART_54 = "Organização Didática (RN 253/2025), Art. 54, p. 17"
TRECHOS = [{"citacao": f"[{ART_54}]"},
           {"citacao": "[Organização Didática (RN 253/2025), Art. 53, p. 17]"}]


def test_extrair_citacoes_sem_repetir():
    resposta = f"Não pode [{ART_54}]. Só depois do 1º período [{ART_54}]."
    assert answer.extrair_citacoes(resposta) == [ART_54]


def test_rotulo_com_paragrafo_no_lugar_da_pagina_e_corrigido():
    resposta = "Não pode [Organização Didática (RN 253/2025), Art. 54, § 2º]."
    assert answer.corrigir_rotulos(resposta, TRECHOS) == f"Não pode [{ART_54}]."


def test_rotulo_com_pagina_errada_e_corrigido():
    resposta = "Não pode [Organização Didática (RN 253/2025), Art. 54, p. 99]."
    assert answer.corrigir_rotulos(resposta, TRECHOS) == f"Não pode [{ART_54}]."


def test_rotulo_dos_dados_do_suap_e_retirado():
    # Não é documento: a IA citando a situação do aluno
    resposta = "Você tem 8 faltas [Situação do aluno]."
    assert answer.corrigir_rotulos(resposta, TRECHOS) == "Você tem 8 faltas."


def test_rotulo_de_artigo_que_nao_veio_nos_trechos_fica_como_esta():
    resposta = "Ver [Organização Didática (RN 253/2025), Art. 99, p. 30]."
    assert answer.corrigir_rotulos(resposta, TRECHOS) == resposta


def test_colchetes_de_largura_total_e_espacos_especiais_sao_normalizados():
    texto = "Não pode 【Organização Didática (RN 253/2025), Art. 54, § 2º】"
    limpo = texto.translate(llm.CARACTERES_ESPECIAIS)
    assert limpo == "Não pode [Organização Didática (RN 253/2025), Art. 54, § 2º]"


def test_chamar_llm_limpa_a_saida_do_modelo(monkeypatch):
    monkeypatch.setattr(llm.config, "LLM_PROVEDOR", "ollama")
    monkeypatch.setattr(llm, "_chamar_ollama",
                        lambda mensagens, ao_receber, modelo: "<think>x</think>Sim 【Doc, p. 1】")
    assert llm.chamar_llm("sistema", "pergunta") == "Sim [Doc, p. 1]"


def test_rotulo_de_citacao_de_artigo_e_de_ppc():
    artigo = {"documento": "Organização Didática (RN 253/2025)", "artigo": "114",
              "parte": "Resolução", "pagina": 27}
    ppc = {"documento": "PPC do Curso de Análise e Desenvolvimento de Sistemas "
                        "(Resolução 70/2022)", "artigo": "", "parte": "", "pagina": 62}
    anexo = {"documento": "POLAE (RN 35/2021)", "artigo": "6", "parte": "Anexo", "pagina": 17}
    assert rotulo_citacao(artigo) == "[Organização Didática (RN 253/2025), Art. 114, p. 27]"
    assert rotulo_citacao(ppc).endswith("(Resolução 70/2022), p. 62]")
    assert rotulo_citacao(anexo) == "[POLAE (RN 35/2021), Art. 6 do Anexo, p. 17]"
