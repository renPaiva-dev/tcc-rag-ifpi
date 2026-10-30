"""
Interface de chat do assistente acadêmico (Streamlit).

Uso:
    streamlit run src/app.py

Cada pergunta é respondida de forma independente (o assistente não lembra
das perguntas anteriores), igual ao que é medido na avaliação.
"""

import csv
import json
import re
from datetime import datetime

import config  # primeiro: ativa o modo offline do modelo, se já baixado

import streamlit as st

import suap
from answer import ErroLLM, extrair_citacoes, responder, responder_sem_rag
from retrieve import carregar_colecao, carregar_modelo, cursos_disponiveis

st.set_page_config(page_title="Assistente Acadêmico IFPI", page_icon="🎓",
                   layout="centered")

# Memória de conversa: quantas trocas anteriores ajudam a entender a pergunta nova
MEMORIA_DE_TROCAS = 3

# Perguntas de exemplo da tela inicial. Só entram perguntas cuja resposta foi
# conferida contra os documentos.
SUGESTOES = [
    "Posso trancar a matrícula no primeiro período?",
    "Quantas horas de atividades complementares preciso fazer?",
    "Perdi uma prova, posso fazer segunda chamada?",
    "Como peço quebra de pré-requisito?",
]

# Com o aluno conectado ao SUAP, as sugestões passam a ser sobre a situação dele
SUGESTOES_ALUNO = [
    "Quantas faltas ainda posso ter em cada disciplina?",
    "Em quais disciplinas vou precisar fazer exame final?",
    "Quanto preciso tirar no exame final?",
    "Quantas horas complementares ainda me faltam?",
]

SOBRESCRITOS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")

st.markdown("""
<style>
.cabecalho {
    background: linear-gradient(135deg, #2F9E41 0%, #1E6B2B 100%);
    color: white; border-radius: 12px; padding: 1.1rem 1.4rem; margin-bottom: 1.2rem;
}
.cabecalho h1 { color: white; font-size: 1.55rem; margin: 0; padding: 0; }
.cabecalho p { color: #E3F4E6; margin: .25rem 0 0; font-size: .95rem; }
.cabecalho .faixa { display: inline-block; width: 28px; height: 4px;
                    background: #CD191E; border-radius: 2px; margin-bottom: .5rem; }
.fontes { font-size: .85rem; border-top: 1px solid rgba(128,128,128,.3);
          margin-top: .6rem; padding-top: .5rem; }
.fontes a { text-decoration: none; }
</style>
""", unsafe_allow_html=True)


@st.cache_resource(show_spinner="Carregando o modelo de busca...")
def preparar():
    """Carrega o modelo de embeddings e o banco uma vez, ao abrir o app."""
    carregar_modelo()
    carregar_colecao()


@st.cache_data
def links_dos_documentos():
    """Nome de citação do documento -> link do PDF oficial (data/documentos.csv)."""
    with open(config.ARQUIVO_DOCUMENTOS, encoding="utf-8") as f:
        return {linha["nome_citacao"]: linha["url_fonte"] for linha in csv.DictReader(f)}


def numerar_citacoes(resposta):
    """
    Troca os rótulos [Documento, Art. X, p. Y] do texto por números sobrescritos
    (¹ ²...) e devolve o texto limpo e a lista de citações na ordem dos números.
    """
    citacoes = extrair_citacoes(resposta)
    for n, citacao in enumerate(citacoes, start=1):
        resposta = re.sub(r"\s*\[" + re.escape(citacao) + r"\]",
                          str(n).translate(SOBRESCRITOS), resposta)
    return resposta, citacoes


def link_da_citacao(citacao):
    """Liga a citação ao PDF oficial do documento citado."""
    for documento, link in links_dos_documentos().items():
        if citacao.startswith(documento):
            return f'<a href="{link}" target="_blank">{citacao}</a>'
    return citacao


def reformatar_trecho(texto):
    """
    Deixa o trecho legível: tira o cabeçalho técnico da primeira linha e junta
    as linhas quebradas pelo PDF, mantendo as quebras antes de §, incisos e alíneas.
    """
    cabecalho, _, corpo = texto.partition("\n")
    corpo = re.sub(r"\n(?!(§|Art\.|Parágrafo|[IVXLC]+\s*[-–—]|[a-z]\)))", " ", corpo)
    secao = cabecalho.split(" | ")[-1] if " | " in cabecalho else ""
    return secao, corpo.replace("\n", "  \n")


def mostrar_fontes(resultado, citacoes):
    if citacoes:
        linhas = "<br>".join(f"{str(n).translate(SOBRESCRITOS)} {link_da_citacao(c)}"
                             for n, c in enumerate(citacoes, start=1))
        st.markdown(f'<div class="fontes"><b>Fontes</b><br>{linhas}</div>',
                    unsafe_allow_html=True)
    if resultado["fontes"]:
        with st.expander("Ver os trechos das normas que foram consultados"):
            for fonte in resultado["fontes"]:
                secao, corpo = reformatar_trecho(fonte["trecho"])
                st.markdown(f"**{fonte['citacao'].strip('[]')}**")
                if secao:
                    st.caption(secao)
                st.markdown(corpo)
                st.divider()


def registrar_avaliacao(resultado, chave):
    """Guarda o 👍/👎 do aluno (pergunta e resposta, sem dados pessoais)."""
    nota = st.session_state.get(chave)
    if nota is None or resultado.get("usou_suap"):
        return
    config.ARQUIVO_AVALIACOES.parent.mkdir(parents=True, exist_ok=True)
    with open(config.ARQUIVO_AVALIACOES, "a", encoding="utf-8") as f:
        f.write(json.dumps({"timestamp": datetime.now().isoformat(timespec="seconds"),
                            "util": nota == 1, "pergunta": resultado["pergunta"],
                            "resposta": resultado["resposta"], "curso": resultado.get("curso"),
                            "modelo": resultado["modelo"]}, ensure_ascii=False) + "\n")


def mostrar_resposta(resultado, n=None):
    if resultado.get("pergunta_completa"):
        # Pergunta de seguimento: mostra como o assistente a entendeu
        st.caption(f"Entendi como: _{resultado['pergunta_completa']}_")
    texto, citacoes = numerar_citacoes(resultado["resposta"])
    st.markdown(texto)
    mostrar_fontes(resultado, citacoes)
    if config.VERSAO_PUBLICA and n is not None:
        st.feedback("thumbs", key=f"avaliacao_{n}", on_change=registrar_avaliacao,
                    args=(resultado, f"avaliacao_{n}"))
    segundos = f"{resultado['tempo_ms'] / 1000:.1f}".replace(".", ",")
    rodape = f"Respondido em {segundos} s"
    if resultado.get("usou_suap"):
        rodape += " · 📋 com os dados do seu boletim no SUAP"
    if resultado["modo"] == "sem_rag":
        rodape += " · ⚠️ sem consultar os documentos (modo de comparação)"
    st.caption(rodape)


def boas_vindas():
    st.markdown(
        "Tire dúvidas sobre as **normas da graduação do IFPI**: matrícula e trancamento, "
        "avaliação e aprovação, segunda chamada, TCC, estágio, atividades complementares, "
        "calendário acadêmico e assistência estudantil. Toda resposta mostra o artigo "
        "de onde veio.")
    st.markdown("**Experimente perguntar:**")
    colunas = st.columns(2)
    sugestoes = SUGESTOES_ALUNO if st.session_state.get("aluno") else SUGESTOES
    for i, sugestao in enumerate(sugestoes):
        if colunas[i % 2].button(sugestao, use_container_width=True, key=f"sug{i}"):
            st.session_state.pendente = sugestao
            st.rerun()


def curso_do_aluno(aluno):
    """Curso do SUAP ('Tecnologia em ...') -> opção do seletor ('... (Campus)'), se houver PPC."""
    # O SUAP pode trazer o nome do curso ou só um código (ex.: "11TADS");
    # a matriz costuma trazer o nome por extenso
    for texto in (aluno.get("curso", ""), aluno.get("matriz", "")):
        nome = suap._sem_acento(texto)
        for i, opcao in enumerate(cursos_disponiveis()):
            curso = suap._sem_acento(opcao.rsplit(" (", 1)[0])
            if nome and (nome.startswith(curso) or curso in nome):
                return i
    return None


def conectar_suap():
    """Login no SUAP ou aluno de demonstração. Os dados ficam só na sessão."""
    aluno = st.session_state.get("aluno")
    if aluno:
        st.success(f"**{aluno['nome']}**  \n{aluno['curso']} · {aluno['periodo']}", icon="📋")
        if "turmas" not in aluno and aluno not in suap.PERFIS_DEMO.values():
            # Login feito antes de o assistente ler horários e avaliações
            st.warning("Saia e entre de novo no SUAP para o assistente ver seus horários, "
                       "aulas e próximas avaliações.")
        st.caption("As respostas podem usar suas faltas e notas. Seus dados ficam só "
                   "nesta sessão e não são gravados."
                   + (" Com a IA por API, eles vão junto com a pergunta para o serviço "
                      "da IA." if config.LLM_PROVEDOR == "api" else ""))
        if st.button("Sair do SUAP", use_container_width=True):
            del st.session_state["aluno"]
            st.rerun()
        return
    if config.SUAP_HABILITADO:
        with st.form("login_suap"):
            usuario = st.text_input("Matrícula")
            senha = st.text_input("Senha", type="password")
            if st.form_submit_button("Entrar com o SUAP", use_container_width=True):
                try:
                    with st.spinner("Buscando seu boletim..."):
                        st.session_state.aluno = suap.carregar_aluno(suap.entrar(usuario, senha))
                    st.rerun()
                except suap.ErroSUAP as erro:
                    st.error(str(erro))
        st.caption("A senha é usada só para pedir o acesso ao SUAP e não é guardada."
                   + (" Com a IA por API, suas faltas e notas vão junto com a pergunta "
                      "para o serviço da IA." if config.LLM_PROVEDOR == "api" else ""))
    demo = st.selectbox("Ou use um aluno de demonstração", list(suap.PERFIS_DEMO),
                        index=None, placeholder="Aluno fictício")
    if demo:
        st.session_state.aluno = suap.PERFIS_DEMO[demo]
        st.rerun()


preparar()

with st.sidebar:
    st.subheader("Seu curso")
    aluno = st.session_state.get("aluno")
    curso = st.selectbox(
        "Seu curso", cursos_disponiveis(), label_visibility="collapsed",
        index=curso_do_aluno(aluno) if aluno else None,
        placeholder="Escolha seu curso",
        help="Com o curso escolhido, as respostas também usam o Projeto Pedagógico "
             "(PPC) dele: matriz curricular, carga horária, TCC, estágio etc.")
    if not curso:
        st.caption("Sem curso escolhido, o assistente usa só as normas que valem "
                   "para todos os cursos de graduação.")
    st.subheader("Sua situação no SUAP")
    conectar_suap()
    st.subheader("Sobre o assistente")
    st.markdown(
        "Responde com base nos documentos oficiais do IFPI:\n"
        "- Organização Didática (RN 253/2025)\n"
        "- Regulamentos de TCC, estágio, atividades complementares, "
        "quebra de pré-requisito e eletivas\n"
        "- Calendário Acadêmico 2026\n"
        "- Política de Assistência Estudantil\n"
        "- PPCs dos cursos superiores do campus Teresina Central")
    if config.VERSAO_PUBLICA:
        st.warning("**Protótipo de TCC, não é um serviço oficial do IFPI.** As respostas "
                   "podem conter erros: confira sempre a fonte citada.", icon="⚠️")
    st.info("As respostas são geradas por IA. Para decisões importantes, "
            "confirme com a Coordenação do seu curso.", icon="ℹ️")
    st.divider()
    sem_rag = st.toggle("Modo de comparação (sem RAG)",
                        help="A IA responde só com o que já sabe, sem consultar os "
                             "documentos. Usado no TCC para mostrar a diferença que o "
                             "RAG faz.")
    if st.button("Nova conversa", use_container_width=True):
        st.session_state.historico = []
        st.rerun()

st.markdown("""
<div class="cabecalho">
  <div class="faixa"></div>
  <h1>🎓 Assistente Acadêmico IFPI</h1>
  <p>Respostas sobre as normas da graduação, com a fonte de cada informação</p>
</div>
""", unsafe_allow_html=True)

if "historico" not in st.session_state:
    st.session_state.historico = []  # lista de resultados de responder()

pergunta = st.chat_input("Digite sua dúvida sobre as normas do IFPI...")
pergunta = pergunta or st.session_state.pop("pendente", None)

if not st.session_state.historico and not pergunta:
    boas_vindas()

for n, resultado in enumerate(st.session_state.historico):
    with st.chat_message("user"):
        st.markdown(resultado["pergunta"])
    with st.chat_message("assistant", avatar="🎓"):
        mostrar_resposta(resultado, n)

if (pergunta and config.VERSAO_PUBLICA
        and len(st.session_state.historico) >= config.PERGUNTAS_POR_SESSAO):
    st.warning("Você chegou ao limite de perguntas desta sessão. Clique em "
               "\"Nova conversa\" para continuar.")
    pergunta = None

if pergunta:
    with st.chat_message("user"):
        st.markdown(pergunta)
    with st.chat_message("assistant", avatar="🎓"):
        area = st.empty()
        area.markdown("_Consultando as normas..._")
        # Mostra o texto enquanto a IA escreve; no fim, troca pela versão formatada
        ao_receber = lambda parcial: area.markdown(numerar_citacoes(parcial)[0] + " ▌")
        try:
            if sem_rag:
                resultado = responder_sem_rag(pergunta, ao_receber=ao_receber)
            else:
                # Memória: as últimas trocas, para entender perguntas de seguimento
                anteriores = [(r["pergunta"], r["resposta"]) for r in
                              st.session_state.historico[-MEMORIA_DE_TROCAS:]]
                resultado = responder(pergunta, ao_receber=ao_receber, curso=curso,
                                      aluno=st.session_state.get("aluno"),
                                      anteriores=anteriores)
        except ErroLLM as erro:
            area.empty()
            st.error(str(erro))
            st.stop()
        area.empty()
        mostrar_resposta(resultado, len(st.session_state.historico))
    st.session_state.historico.append(resultado)
