# Requisitos

Prioridade: **Essencial** (sem ele o sistema não cumpre o objetivo),
**Importante** (melhora muito o uso ou a avaliação) e **Desejável**.

## Requisitos funcionais

| Código | Requisito | Prioridade | Onde |
| --- | --- | --- | --- |
| RF01 | Responder em linguagem natural a perguntas sobre as normas da graduação, com base apenas nos documentos oficiais indexados | Essencial | `answer.py` |
| RF02 | Citar, em cada resposta, o documento, o artigo (quando houver) e a página de onde veio a informação | Essencial | `answer.py`, `retrieve.py` |
| RF03 | Recusar com uma frase fixa e orientar o aluno a procurar a Coordenação quando a informação não estiver nos documentos | Essencial | `answer.py` |
| RF04 | Permitir que o aluno escolha o seu curso, incluindo o PPC desse curso na busca, sem que o PPC de um curso responda pela regra de outro | Essencial | `retrieve.py`, `app.py` |
| RF05 | Mostrar os trechos das normas consultados para cada resposta, com link para o PDF oficial | Importante | `app.py` |
| RF06 | Exibir a resposta à medida que é gerada (*streaming*) | Desejável | `answer.py`, `app.py` |
| RF07 | Sugerir perguntas de exemplo na tela inicial | Desejável | `app.py` |
| RF08 | Oferecer um modo de comparação em que o modelo responde sem consultar os documentos | Importante | `answer.py`, `app.py` |
| RF09 | Registrar cada interação (pergunta, resposta, fontes, recusa, tempo) em log | Importante | `answer.py` |
| RF10 | Indexar novos documentos a partir de um catálogo, sem alterar código | Importante | `ingest.py`, `data/documentos.csv` |
| RF11 | Avaliar o sistema automaticamente com um conjunto de perguntas e gabarito, gerando planilha e métricas | Essencial | `eval/avaliar.py` |
| RF12 | Comparar configurações da busca num conjunto de desenvolvimento separado do gabarito | Importante | `eval/dev_busca.py` |
| RF13 | Calibrar o limiar de similaridade com perguntas respondíveis e fora do escopo | Importante | `eval/calibrar_limiar.py` |
| RF14 | Iniciar uma nova conversa, limpando o histórico da tela | Desejável | `app.py` |
| RF15 | Consultar a situação do aluno no SUAP (faltas, notas, exame final, horas pendentes, histórico), com as contas feitas em código | Importante | `suap.py`, `answer.py` |
| RF16 | Estimar a conclusão do curso a partir do histórico do aluno e da matriz curricular | Desejável | `suap.py` |
| RF17 | Oferecer um modo de demonstração com alunos fictícios | Importante | `suap.py`, `app.py` |
| RF18 | Usar modelo de linguagem local ou por API, escolhido por configuração, com modelos de reserva | Importante | `llm.py`, `config.py` |
| RF19 | Coletar a avaliação (útil ou não útil) de cada resposta na versão pública | Desejável | `app.py` |
| RF20 | Responder sobre horários de aula, aulas dadas, materiais, próximas avaliações e trabalhos com prazo do aluno, lidos do SUAP | Importante | `suap.py`, `answer.py` |
| RF21 | Entender perguntas de seguimento com as últimas trocas da conversa e mostrar como a pergunta foi entendida | Importante | `llm.py`, `app.py` |
| RF22 | Dizer ao aluno, em vez de recusar sem explicar, quando o dado pedido não vem da API do SUAP | Importante | `answer.py` |

## Requisitos não funcionais

| Código | Requisito | Categoria | Como foi atendido |
| --- | --- | --- | --- |
| RNF01 | Custo zero: só ferramentas e modelos gratuitos | Restrição | Ollama + Qwen3 4B, embeddings e reranker abertos, ChromaDB, Streamlit; plano gratuito da Groq como opção |
| RNF02 | Privacidade: com os modelos locais, nenhuma pergunta ou dado do aluno sai do computador; com a API, a interface avisa que a pergunta (e os dados do SUAP, se forem usados) vão ao serviço da IA | Segurança / LGPD | Modelos locais por padrão; a senha do SUAP nunca é guardada nem enviada à IA; os dados ficam só na sessão |
| RNF03 | Rodar numa placa de vídeo de 6 GB e 16 GB de RAM | Restrição | Qwen3 4B quantizado + reranker em meia precisão: ~4,8 GB de VRAM |
| RNF04 | Tempo médio de resposta de até ~10 s | Desempenho | 10,4 s medidos na avaliação com reranker |
| RNF05 | Respostas determinísticas: a mesma pergunta gera a mesma resposta | Confiabilidade | Temperatura 0 |
| RNF06 | Reprodutibilidade dos resultados | Manutenibilidade | Versões fixas em `requirements.txt`; a ingestão recria o banco do zero; gabarito versionado antes da avaliação |
| RNF07 | Funcionar sem internet depois da instalação | Disponibilidade | Modelos em `modelos/` e modo offline do Hugging Face |
| RNF08 | Não inventar normas: na dúvida, recusar | Confiabilidade | Duas barreiras: limiar de similaridade e frase de recusa no prompt |
| RNF09 | Interface em português, com linguagem simples | Usabilidade | Prompt e interface em português; respostas de até 150 palavras |
| RNF10 | Parâmetros ajustáveis sem alterar código | Manutenibilidade | Variáveis de ambiente / `.env` (ver README) |
| RNF11 | Escopo restrito à graduação | Restrição | Seções exclusivas dos cursos técnicos ficam fora do banco |
