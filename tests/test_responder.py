"""
Fluxo de uma pergunta (answer.responder) com a busca e o modelo de linguagem
substituídos por versões falsas: roda sem GPU, sem banco e sem API, e confere
as duas barreiras contra a alucinação e o uso dos dados do SUAP.
"""

import pytest

import answer
import suap

ART_54 = "[Organização Didática (RN 253/2025), Art. 54, p. 17]"


def _trecho(similaridade):
    return {"id": "rn253#1", "similaridade": similaridade, "citacao": ART_54,
            "texto": "Art. 54. O trancamento...", "documento": "Organização Didática",
            "artigo": "54", "pagina": 17}


@pytest.fixture
def sistema(monkeypatch):
    """Busca e modelo falsos; guarda as mensagens enviadas ao modelo."""
    estado = {"similaridade": 0.9, "resposta": f"Não pode {ART_54}.", "chamadas": []}

    def chamar(prompt, mensagem, ao_receber=None, modelo=None):
        estado["chamadas"].append({"prompt": prompt, "mensagem": mensagem})
        return estado["resposta"]

    monkeypatch.setattr(answer, "buscar", lambda pergunta, curso=None: [_trecho(estado["similaridade"])])
    monkeypatch.setattr(answer, "trechos_dos_artigos", lambda arquivo, artigos: [])
    monkeypatch.setattr(answer, "chamar_llm", chamar)
    monkeypatch.setattr(answer.config, "LIMIAR_SIMILARIDADE", 0.85)
    return estado


def test_abaixo_do_limiar_recusa_sem_chamar_o_modelo(sistema):
    sistema["similaridade"] = 0.80
    r = answer.responder("Onde fica o estacionamento?", salvar_log=False)
    assert r["recusou"] and r["motivo_recusa"] == "limiar"
    assert sistema["chamadas"] == []


def test_acima_do_limiar_responde_com_a_citacao(sistema):
    r = answer.responder("Posso trancar no primeiro período?", salvar_log=False)
    assert not r["recusou"]
    assert r["citacoes"] == [ART_54.strip("[]")]


def test_frase_de_recusa_do_modelo_vira_recusa_padrao(sistema):
    sistema["resposta"] = answer.FRASE_RECUSA
    r = answer.responder("Pergunta sobre as normas", salvar_log=False)
    assert r["recusou"] and r["motivo_recusa"] == "llm"
    assert answer.ORIENTACAO_RECUSA in r["resposta"]


def test_pergunta_pessoal_passa_mesmo_abaixo_do_limiar(sistema):
    sistema["similaridade"] = 0.70
    r = answer.responder("Quantas faltas ainda posso ter?", salvar_log=False,
                         aluno=suap.PERFIS_DEMO["Aluna regular"])
    assert len(sistema["chamadas"]) == 1
    assert "Situação do aluno" in sistema["chamadas"][0]["mensagem"]
    assert r["usou_suap"] is True


def test_pergunta_geral_nao_leva_os_dados_do_aluno(sistema):
    r = answer.responder("Posso trancar a matrícula no primeiro período?", salvar_log=False,
                         aluno=suap.PERFIS_DEMO["Aluna regular"])
    assert "Situação do aluno" not in sistema["chamadas"][0]["mensagem"]
    assert r["usou_suap"] is False


def test_pergunta_pessoal_com_dados_nao_e_trocada_pela_recusa(sistema):
    # O modelo disse que as normas não tratam do assunto, mas respondeu com o SUAP
    sistema["resposta"] = (f"{answer.FRASE_RECUSA} Pelo seu boletim, a maior média é "
                           "a de Redes de Computadores (9,0).")
    r = answer.responder("Em qual disciplina tive o melhor desempenho?", salvar_log=False,
                         aluno=suap.PERFIS_DEMO["Aluna regular"])
    assert not r["recusou"]
    assert answer.FRASE_RECUSA not in r["resposta"]
    assert "Redes de Computadores" in r["resposta"]


def test_pergunta_pessoal_sem_dados_recusa_explicando_o_que_o_suap_entrega(sistema):
    sistema["resposta"] = answer.FRASE_RECUSA
    r = answer.responder("Como estão meus pedidos de atividade complementar?",
                         salvar_log=False, aluno=suap.PERFIS_DEMO["Aluna regular"])
    assert r["recusou"]
    assert "trabalhos das turmas virtuais" in r["resposta"]


def test_log_nao_guarda_a_resposta_com_dados_do_aluno(sistema, monkeypatch):
    gravados = []
    monkeypatch.setattr(answer, "registrar", gravados.append)
    answer.responder("Quantas faltas ainda posso ter?", aluno=suap.PERFIS_DEMO["Aluna regular"])
    assert gravados[0]["resposta"] == "[omitida: usou dados do SUAP]"
