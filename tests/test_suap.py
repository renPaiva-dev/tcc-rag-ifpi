"""
Contas e leitura dos dados do SUAP (src/suap.py). Nada aqui acessa o SUAP:
as respostas da API são exemplos no formato documentado em /api/docs/.
"""

import pytest

import suap


# --- Contas da Organização Didática (Arts. 114 e 115) ------------------------

@pytest.mark.parametrize("carga, limite", [(60, 15), (80, 20), (40, 10), (30, 7), (100, 25)])
def test_limite_de_faltas_e_25_por_cento_da_carga_horaria(carga, limite):
    assert suap.limite_faltas(carga) == limite


@pytest.mark.parametrize("media, exame", [(5.5, 6.5), (4.0, 8.0), (6.9, 5.1), (6.5, 5.5)])
def test_nota_do_exame_final_para_media_final_6(media, exame):
    assert suap.nota_necessaria_exame(media) == exame


def _disciplina(**campos):
    base = {"nome": "Banco de Dados II", "carga_horaria": 60, "faltas": 8,
            "notas": [7.5, 8.0], "media": 7.8, "exame": None, "situacao": "Cursando"}
    return {**base, **campos}


def test_analisar_aprovado_por_media():
    texto = suap.analisar(_disciplina())
    assert "Ainda pode ter 7 faltas" in texto
    assert "aprovado por média" in texto


def test_analisar_vai_para_exame_e_diz_a_nota_necessaria():
    texto = suap.analisar(_disciplina(notas=[5.0, 6.0], media=5.5))
    assert "vai para o exame final" in texto
    assert "6,5" in texto


def test_analisar_media_abaixo_de_4_reprova_sem_exame():
    assert "sem direito a exame final" in suap.analisar(_disciplina(media=3.5))


def test_analisar_faltas_acima_do_limite():
    texto = suap.analisar(_disciplina(faltas=18))
    assert "Já passou do limite em 3 faltas" in texto


def test_analisar_sem_frequencia_nao_tem_exame_mesmo_com_media_entre_4_e_7():
    texto = suap.analisar(_disciplina(faltas=20, media=5.5))
    assert "sem direito a exame final" in texto


def test_analisar_sem_media_explica_a_regra_em_vez_de_calcular():
    texto = suap.analisar(_disciplina(notas=[], media=None))
    assert "ainda não lançada" in texto
    assert "12 menos a média semestral" in texto


# --- Leitura das respostas da API --------------------------------------------

@pytest.mark.parametrize("valor, numero", [(7.5, 7.5), ("7,5", 7.5), ({"nota": "8"}, 8.0),
                                           (None, None), ("", None), ("—", None)])
def test_numero_aceita_os_formatos_de_nota_do_suap(valor, numero):
    assert suap._numero(valor) == numero


def test_disciplina_do_semestre_separa_media_e_exame_pelo_tipo():
    d = suap._disciplina_semestre({
        "descricao": "Programação Orientada a Objetos", "ch_total_aula": 80, "qtd_faltas": 10,
        "notas": [{"nota": "6,0"}, {"nota": None}],
        "medias": [{"tipo": "Média da Disciplina", "nota": "6,5"},
                   {"tipo": "Exame Final", "nota": "7,0"}],
        "situacao": {"rotulo": "Cursando"}})
    assert d["nome"] == "Programação Orientada a Objetos"
    assert d["notas"] == [6.0]
    assert (d["media"], d["exame"]) == (6.5, 7.0)
    assert d["situacao"] == "Cursando"


def test_requisitos_de_conclusao():
    r = suap._requisitos({"atividades_complementares": {
        "ch_esperada": 100, "ch_cumprida": "64", "ch_pendente": 36}, "outro": "ignorado"})
    assert r == {"atividades_complementares": {"esperad": 100, "cumprid": 64, "pendent": 36}}


def test_data_da_api_vira_formato_brasileiro():
    assert suap._data("2026-10-30") == "30/10/2026"
    assert suap._data("2026-10-30T19:00:00") == "30/10/2026"
    assert suap._data("30/10/2026") == "30/10/2026"


def test_horario_em_codigo_vira_texto():
    texto = suap.horario_por_extenso("2N12 / 4N34")
    assert "segunda-feira, noite, 1º, 2º horários" in texto
    assert "quarta-feira, noite, 3º, 4º horários" in texto
    assert "(código no SUAP: 2N12 / 4N34)" in texto


def test_horario_fora_do_padrao_fica_como_veio():
    assert suap.horario_por_extenso("a combinar") == "a combinar"
    assert suap.horario_por_extenso("") == ""


def test_trabalho_da_turma_virtual():
    t = suap._trabalho({"id": 1, "titulo": "Diagrama de classes", "data_limite": "2026-11-20",
                        "expirado": False, "etapa": 2, "descricao": "", "url": None})
    assert t == {"titulo": "Diagrama de classes", "prazo": "20/11/2026",
                 "expirado": False, "etapa": "2"}


# --- O que entra no prompt ---------------------------------------------------

def _turma(trabalhos):
    return {"disciplina": "Engenharia de Software III", "horario": "3N12", "locais": [],
            "professores": [], "aulas": [], "materiais": [], "trabalhos": trabalhos}


def test_trabalhos_listados_com_prazo_aberto_ou_encerrado():
    linhas = suap._trabalhos_no_resumo([_turma([
        {"titulo": "Projeto", "prazo": "20/11/2026", "expirado": False, "etapa": "2"},
        {"titulo": "Lista 1", "prazo": "01/09/2026", "expirado": True, "etapa": "1"}])])
    assert "Projeto, prazo de entrega 20/11/2026 (prazo aberto)" in linhas[1]
    assert "(prazo encerrado)" in linhas[2]


def test_trabalhos_nao_carregados_sao_avisados_a_ia():
    # Login anterior à leitura dos trabalhos: a turma não tem a chave
    turma = _turma(None)
    del turma["trabalhos"]
    assert "não conseguiu carregar" in suap._trabalhos_no_resumo([turma])[0]


def test_nenhum_trabalho_cadastrado():
    assert "nenhum cadastrado" in suap._trabalhos_no_resumo([_turma([])])[0]


ALUNA = suap.PERFIS_DEMO["Aluna regular"]


def test_resumo_deixa_claro_que_o_semestre_nao_e_o_periodo_do_curso():
    assert "não o período do curso" in suap.resumo(ALUNA, "quantas faltas?")


def test_resumo_so_traz_trabalhos_e_avaliacoes_quando_a_pergunta_pede():
    assert "Trabalhos cadastrados" not in suap.resumo(ALUNA, "quantas faltas ainda posso ter?")
    resumo = suap.resumo(ALUNA, "tenho algum trabalho para entregar?")
    assert "Trabalhos cadastrados" in resumo
    assert "Próximas avaliações cadastradas" in resumo


def test_resumo_traz_historico_com_media_nas_perguntas_de_desempenho():
    resumo = suap.resumo(ALUNA, "em qual disciplina tive o melhor desempenho?")
    assert "Disciplinas de períodos anteriores" in resumo
    assert "Programação Estruturada (2025.2, Aprovado, média 8,2)" in resumo


def test_resumo_traz_horario_por_extenso():
    resumo = suap.resumo(ALUNA, "tenho alguma aula na sexta?")
    assert "sexta-feira, noite" in resumo


@pytest.mark.parametrize("pergunta, pessoal", [
    ("Quantas faltas ainda posso ter?", True),
    ("Tenho algum trabalho para entregar?", True),
    ("Qual a minha média em Redes?", True),
    ("Como vai Banco de Dados II?", True),            # cita disciplina do aluno
    ("Em qual disciplina tive o melhor desempenho?", True),
    ("Posso trancar a matrícula no primeiro período?", False),
    ("Quantas horas tem o estágio do curso?", False),
])
def test_pergunta_pessoal(pergunta, pessoal):
    assert suap.pergunta_pessoal(pergunta, ALUNA) is pessoal


# --- Previsão de conclusão ---------------------------------------------------

def _materia(codigo, modulo, prerequisitos=()):
    return {"codigo": codigo, "modulo": modulo, "disciplina": f"D{codigo}",
            "ch": 60, "prerequisitos": list(prerequisitos)}


def test_simulacao_respeita_pre_requisitos():
    pendentes = [_materia("A", 5), _materia("B", 6, ["A"])]
    plano = suap._simular(pendentes, feitas=set(), periodo_atual="2026.1",
                          oferta_anual=False, impares_no_1o=True)
    assert [sem for sem, _ in plano] == ["2026.2", "2027.1"]
    assert [d["codigo"] for d in plano[0][1]] == ["A"]


def test_simulacao_com_quebra_de_pre_requisito_adianta_a_conclusao():
    pendentes = [_materia("A", 5), _materia("B", 6, ["A"])]
    plano = suap._simular(pendentes, set(), "2026.1", False, True, quebras=1)
    assert len(plano) == 1


def test_quebra_nao_vale_para_tcc_nem_extensao():
    assert not suap._aceita_quebra({"disciplina": "Trabalho de Conclusão de Curso"})
    assert not suap._aceita_quebra({"disciplina": "Extensão Curricular 1"})
    assert suap._aceita_quebra({"disciplina": "Banco de Dados II"})


def test_simulacao_com_oferta_anual_espera_o_semestre_do_modulo():
    # Módulo par só é ofertado no 2º semestre quando os ímpares são no 1º
    plano = suap._simular([_materia("B", 6)], set(), "2026.2", True, True)
    assert plano[-1][0] == "2027.2"
